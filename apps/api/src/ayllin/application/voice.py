"""Read-only voice use case. Spoken requests cannot execute commands."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

from ayllin.application.dashboard import DashboardService
from ayllin.application.ports import ProjectNotes


def clock(stamp):
    return (
        datetime.fromtimestamp(stamp, ZoneInfo("America/Chicago")).strftime("%I:%M %p Central Time")
        if stamp
        else "not scheduled"
    )


class VoiceService:
    def __init__(self, dashboard: DashboardService, notes: ProjectNotes):
        self.dashboard = dashboard
        self.notes = notes

    def reply(self, query, language="en-US"):
        if re.search(r"\bnetryxa\b", query, re.I) and not re.search(
            r"\b(send|submit|delete|cancel|apply|upload|purchase|approve)\b", query, re.I
        ):
            return {
                "topic": "netryxa",
                "answer": (
                    "तपाईं आफ्नो परियोजनाको नाम के राख्न चाहनुहुन्छ? नाम लेखेर ZIP डाउनलोड गर्नुहोस्।"
                    if language == "ne-NP"
                    else "What would you like to name your project? Enter the name below, then download your renamed Netryxa project."
                ),
                "action": "netryxa_project",
                "read_only": True,
                "language": language,
            }
        if language == "ne-NP":
            return self.nepali_reply(query)
        if re.search(r"\b(send|submit|delete|cancel|apply|upload|purchase|approve)\b", query, re.I):
            return {
                "topic": "read_only",
                "answer": "This voice interface only reads status. It cannot send, submit, delete, approve, or change anything.",
            }
        data = self.dashboard.build_dashboard()
        lower = query.lower()
        if re.search(r"notification|discord|alert", lower):
            config = data["notifications"]
            last = config["recent"][0] if config["recent"] else None
            answer = "Discord alerts are " + ("enabled. " if config["enabled"] else "not enabled. ")
            if last:
                answer += "The latest alert delivery is " + last["discord_state"] + ". "
            else:
                answer += "No alert has been recorded. "
            answer += (
                "Gmail checks every three hours. Checks with no new vacancy emails stay quiet."
            )
            topic = "notifications"
        elif re.search(r"project|development|build|progress", lower):
            answer = "The Ayllin backend is " + (
                "online. " if data["worker_healthy"] else "reporting a stale worker. "
            )
            answer += "The monorepo contains a React dashboard, FastAPI backend, and Android companion. Spoken phone behavior is not yet verified after this migration. Custom wake-word activation is not implemented. "
            note = self.notes.latest()
            if note:
                answer += "Latest project note: " + note + "."
            topic = "project"
        elif re.search(r"email|job|vacanc|match", lower):
            answer = f"Ayllin has {data['job_count']} vacancy-related emails in {data['job_groups']} grouped entries. "
            if data["jobs"]:
                job = data["jobs"][0]
                answer += (
                    "The highest available resume overlap is "
                    + (job["role_title"] or job["subject"])
                    + ". "
                )
            answer += (
                "The next Gmail check is "
                + clock(data["gmail"].get("next_sync"))
                + ". These are email matches, not verified open vacancies."
            )
            topic = "jobs"
        else:
            priorities = data["priorities"][:3]
            answer = (
                ("Your next priorities are: " + "; ".join(p["title"] for p in priorities) + ".")
                if priorities
                else "No pending priorities are present in the connected data."
            )
            answer += " Worker status is " + (
                "online." if data["worker_healthy"] else "stale; check your server."
            )
            topic = "priorities"
        return {
            "topic": topic,
            "answer": answer,
            "generated_at": data["generated_at"],
            "read_only": True,
        }

    def nepali_reply(self, query):
        if re.search(
            r"\b(send|submit|delete|cancel|apply|upload|purchase|approve)\b|पठाऊ|मेटाऊ|मेटाइ|आवेदन दे|स्वीकृत गर|रद्द गर",
            query,
            re.I,
        ):
            return {
                "topic": "read_only",
                "answer": "यो आवाज सेवाले जानकारी मात्र दिन्छ। यसबाट इमेल पठाउन, आवेदन दिन, मेटाउन वा परिवर्तन गर्न मिल्दैन।",
                "language": "ne-NP",
                "read_only": True,
            }
        data = self.dashboard.build_dashboard()
        lower = query.lower()
        if re.search(r"notification|discord|alert|सूचना|नोटिफिकेसन|डिस्कर्ड", lower):
            config = data["notifications"]
            last = config["recent"][0] if config["recent"] else None
            answer = "डिस्कर्डका सूचनाहरू " + (
                "सक्रिय छन्। " if config["enabled"] else "अहिले सक्रिय छैनन्। "
            )
            if last:
                states = {
                    "sent": "पठाइएको पुष्टि भएको छ",
                    "pending": "पठाउन बाँकी छ",
                    "sending": "पठाउने क्रममा छ",
                    "unknown": "पठाइएको पुष्टि भएको छैन",
                    "failed": "पठाउन असफल भएको छ",
                    "disabled": "पठाउन बन्द गरिएको छ",
                }
                answer += (
                    "पछिल्लो सूचनाको अवस्था: "
                    + states.get(last["discord_state"], "समीक्षा आवश्यक छ")
                    + "। "
                )
            else:
                answer += "अहिलेसम्म कुनै सूचना रेकर्ड भएको छैन। "
            answer += "इमेल हरेक तीन घण्टामा जाँच गरिन्छ। नयाँ जागिरसम्बन्धी इमेल नआएमा सूचना पठाइँदैन।"
            topic = "notifications"
        elif re.search(r"project|development|build|progress|परियोजना|प्रगति|प्रोजेक्ट", lower):
            answer = "आयलिनको पृष्ठभूमि सेवा " + (
                "चलिरहेको छ। " if data["worker_healthy"] else "अद्यावधिक नभएको देखिन्छ। "
            )
            answer += "एन्ड्रोइड एपको नयाँ रूप तयार छ। एप निर्माण र लिन्ट जाँच सफल भएका छन्। नेपाली आवाजको उपलब्धता फोनको आवाज सेवामा निर्भर हुन्छ। हे आयलिन भनेर स्वतः सक्रिय हुने सुविधा अझै बनाइएको छैन।"
            topic = "project"
        elif re.search(r"email|job|vacanc|match|इमेल|जागिर|रोजगार|अवसर", lower):
            answer = f"आयलिनमा जागिरसम्बन्धी {data['job_count']} इमेल छन्। तिनलाई {data['job_groups']} समूहमा राखिएको छ। "
            if data["jobs"]:
                first = data["jobs"][0]
                answer += (
                    "तपाईंको बायोडाटासँग सबैभन्दा धेरै मेल खाने उपलब्ध इमेल: "
                    + (first["role_title"] or first["subject"])
                    + "। "
                )
            stamp = data["gmail"].get("next_sync")
            if data["gmail"]["state"] == "needs_reauth":
                answer += "अर्को इमेल जाँचका लागि फेरि अनुमति दिनुपर्छ। "
            elif stamp:
                answer += (
                    "अर्को इमेल जाँच सेन्ट्रल समय अनुसार "
                    + datetime.fromtimestamp(stamp, ZoneInfo("America/Chicago")).strftime(
                        "%I:%M %p"
                    )
                    + " मा हुनेछ। "
                )
            answer += (
                "यी इमेलमा आधारित मिलान हुन्। जागिर अझै खुला छ वा तपाईं योग्य हुनुहुन्छ भन्ने पुष्टि गरिएको छैन।"
            )
            topic = "jobs"
        else:
            priorities = data["priorities"][:3]
            answer = (
                ("तपाईंले हेर्नुपर्ने मुख्य कामहरू: " + "। ".join(p["title"] for p in priorities) + "।")
                if priorities
                else "जोडिएका खाताको जानकारीमा अहिले कुनै बाँकी प्राथमिकता देखिँदैन।"
            )
            answer += " आयलिनको सेवा " + (
                "चलिरहेको छ।" if data["worker_healthy"] else "जाँच गर्न आवश्यक छ।"
            )
            topic = "priorities"
        return {
            "topic": topic,
            "answer": answer,
            "generated_at": data["generated_at"],
            "read_only": True,
            "language": "ne-NP",
        }
