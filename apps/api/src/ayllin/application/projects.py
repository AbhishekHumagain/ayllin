"""Generate a named source archive without shell commands or running template code."""

import io
import re
from zipfile import ZIP_DEFLATED, ZipFile

from ayllin.application.ports import ProjectTemplate
from ayllin.domain.projects import project_name


class NetryxaService:
    def __init__(self, template: ProjectTemplate):
        self.template = template

    def download(self, value: str) -> tuple[str, bytes]:
        name = project_name(value)
        output = io.BytesIO()
        with ZipFile(output, "w", ZIP_DEFLATED) as archive:
            for path, data in self.template.files():
                target = path.replace("Static", name).replace("static", name.lower())
                if not path.endswith((".png", ".ico", ".py")):
                    text = data.decode("utf-8-sig")
                    text = text.replace("Static", name).replace(
                        "Use" + name + "Files", "UseStaticFiles"
                    )
                    if path.endswith((".json", ".yml", ".yaml")) or path == ".env.example":
                        text = re.sub(r"\bstatic\b", name.lower(), text)
                    data = text.encode("utf-8")
                archive.writestr(f"{name}/{target}", data)
        return f"{name}.zip", output.getvalue()
