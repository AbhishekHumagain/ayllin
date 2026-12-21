"""Named source downloads are explicit, isolated from account data and provider code."""

import io
from contextlib import contextmanager
from dataclasses import replace
from zipfile import ZipFile

import httpx
import pytest
from ayllin.api import create_app
from ayllin.application.projects import NetryxaService
from ayllin.bootstrap import build_services
from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure import netryxa
from fastapi.testclient import TestClient


class Template:
    def __init__(self):
        self.calls = 0

    def files(self):
        self.calls += 1
        return (
            ("Static.sln", b"Static.API\\Static.API.csproj Static.Domain\\Static.Domain.csproj"),
            (
                "Static.API/Static.API.csproj",
                b'<Project><ProjectReference Include="../Static.Domain/Static.Domain.csproj" /></Project>',
            ),
            ("Static.Domain/Static.Domain.csproj", b"<Project />"),
            (
                "Static.API/Program.cs",
                b"namespace Static.API; public static class StaticApp { void Run() { app.UseStaticFiles(); } }",
            ),
            ("keycloak/realm-static.json", b'{"realm":"static", "clientId":"static-client"}'),
            (".env.example", b"Keycloak__Realm=static"),
            ("Dockerfile", b'ENTRYPOINT ["dotnet", "Static.API.dll"]'),
            ("tools/generate_project.py", b'PREFIX = next(ROOT.glob("*.sln")).stem'),
            ("LICENSE", b"MIT License"),
        )


def template_archive(extra=None):
    output = io.BytesIO()
    with ZipFile(output, "w") as archive:
        for name, content in Template().files() + tuple(extra or []):
            archive.writestr("Netryxa-revision/" + name, content)
    return output.getvalue()


def test_solution_projects_namespaces_configs_and_entrypoint_are_renamed():
    name, content = NetryxaService(Template()).download("Inventory")
    assert name == "Inventory.zip"
    with ZipFile(io.BytesIO(content)) as archive:
        assert all(path.startswith("Inventory/") for path in archive.namelist())
        assert b"Inventory.API\\Inventory.API.csproj" in archive.read("Inventory/Inventory.sln")
        assert b"../Inventory.Domain/Inventory.Domain.csproj" in archive.read(
            "Inventory/Inventory.API/Inventory.API.csproj"
        )
        code = archive.read("Inventory/Inventory.API/Program.cs")
        assert b"namespace Inventory.API" in code and b"class InventoryApp" in code
        assert b"public static class" in code and b"app.UseStaticFiles()" in code
        assert b'"realm":"inventory"' in archive.read("Inventory/keycloak/realm-inventory.json")
        assert b"Keycloak__Realm=inventory" in archive.read("Inventory/.env.example")
        assert b"Inventory.API.dll" in archive.read("Inventory/Dockerfile")
        assert archive.read("Inventory/LICENSE") == b"MIT License"


@pytest.mark.parametrize(
    "name",
    ["", "../Oops", "My Project", "lowercase", "Static", "Con", "COM1", "Bad\r\nHeader", "X" * 51],
)
def test_invalid_name_does_not_fetch_template(name):
    template = Template()
    with pytest.raises(ApplicationError) as error:
        NetryxaService(template).download(name)
    assert error.value.status == 400 and template.calls == 0


def test_template_filter_excludes_secrets_and_build_outputs():
    payload = template_archive(
        [
            (".env", b"secret"),
            ("Static.API/.env", b"secret"),
            ("Static.API/obj/settings.json", b"local"),
            ("private.json", b"secret"),
        ]
    )
    files = dict(netryxa.read_template(payload))
    assert ".env.example" in files
    assert ".env" not in files and "Static.API/.env" not in files
    assert "Static.API/obj/settings.json" not in files and "private.json" not in files


@pytest.mark.parametrize(
    "path", ["../escape.cs", "/absolute.cs", "Static.API/../../escape.cs", "Static.API\\escape.cs"]
)
def test_template_paths_are_not_extracted_or_trusted(path):
    with pytest.raises(ValueError):
        netryxa.read_template(template_archive([(path, b"data")]))


def test_template_is_cached_and_source_is_pinned(monkeypatch):
    calls = []

    @contextmanager
    def fetch(method, url, **kwargs):
        calls.append(url)
        yield httpx.Response(200, content=template_archive(), request=httpx.Request(method, url))

    monkeypatch.setattr(netryxa.httpx, "stream", fetch)
    template = netryxa.NetryxaTemplate()
    assert template.files() == template.files()
    assert calls == [netryxa.NETRYXA_ARCHIVE]
    assert netryxa.NETRYXA_REVISION in calls[0]


def test_template_fetch_errors_hide_provider_details(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("private upstream token")

    monkeypatch.setattr(netryxa.httpx, "stream", fail)
    with pytest.raises(ApplicationError) as error:
        netryxa.NetryxaTemplate().files()
    assert error.value.status == 503 and "token" not in str(error.value)


def test_download_auth_origin_and_response(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    template = Template()
    services = replace(build_services(), projects=NetryxaService(template))
    with TestClient(create_app(services=services)) as client:
        endpoint = "/api/projects/netryxa/download"
        assert client.post(endpoint, json={"project_name": "Inventory"}).status_code == 401
        auth = ("ayllin", "test-only-password")
        assert (
            client.post(
                endpoint,
                json={"project_name": "Inventory"},
                auth=auth,
                headers={"Origin": "https://other.example"},
            ).status_code
            == 403
        )
        assert template.calls == 0
        assert (
            client.post(endpoint, json={"project_name": "../Escape"}, auth=auth).status_code == 400
        )
        assert (
            client.post(
                endpoint,
                json={"project_name": "Inventory", "source_url": "https://other.example"},
                auth=auth,
            ).status_code
            == 422
        )
        response = client.post(endpoint, json={"project_name": "Inventory"}, auth=auth)
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/zip"
        assert response.headers["content-disposition"] == 'attachment; filename="Inventory.zip"'
        assert response.headers["cache-control"] == "no-store"
        assert template.calls == 1


def test_netryxa_prompt_never_downloads_or_reads_private_dashboard():
    from ayllin.application.voice import VoiceService

    voice = VoiceService(object(), object())
    for language in ["en-US", "ne-NP"]:
        reply = voice.reply("Download Netryxa", language)
        assert reply["action"] == "netryxa_project"
        assert reply["topic"] == "netryxa" and reply["read_only"]
        assert reply["language"] == language
    assert "name your project" in voice.reply("Create a Netryxa project")["answer"]


def test_download_patches_framework_family_without_downgrading_or_audit_bypass():
    import xml.etree.ElementTree as ET

    props = b"""<Project><ItemGroup>
        <PackageVersion Include="Microsoft.Extensions.Identity.Core" Version="10.0.10" />
        <PackageVersion Include="Microsoft.Extensions.DependencyInjection.Abstractions" Version="10.0.10" />
        <PackageVersion Include="Microsoft.AspNetCore.Identity.EntityFrameworkCore" Version="10.0.18" />
        <PackageVersion Include="System.Security.Cryptography.Xml" Version="10.0.13" />
        <PackageVersion Include="System.Security.Cryptography.Pkcs" Version="10.0.13" />
        <PackageVersion Include="Other.Library" Version="10.0.10" />
        </ItemGroup></Project>"""
    files = dict(netryxa.read_template(template_archive([("Directory.Packages.props", props)])))
    root = ET.fromstring(files["Directory.Packages.props"])
    versions = {node.get("Include"): node.get("Version") for node in root.iter("PackageVersion")}
    assert versions["Microsoft.Extensions.Identity.Core"] == "10.0.16"
    assert versions["Microsoft.Extensions.DependencyInjection.Abstractions"] == "10.0.16"
    assert versions["Microsoft.AspNetCore.Identity.EntityFrameworkCore"] == "10.0.18"
    assert versions["System.Security.Cryptography.Xml"] == "10.0.16"
    assert versions["System.Security.Cryptography.Pkcs"] == "10.0.16"
    assert versions["Other.Library"] == "10.0.10"
    assert b"NuGetAudit" not in files["Directory.Packages.props"]
