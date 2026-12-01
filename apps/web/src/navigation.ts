import {
  LayoutDashboard,
  BriefcaseBusiness,
  Link2,
  AudioLines,
} from "lucide-react";
export type Page = "/" | "/job-emails" | "/connections" | "/voice";
export const navigation = [
  { path: "/", label: "Overview", icon: LayoutDashboard },
  { path: "/job-emails", label: "Job matches", icon: BriefcaseBusiness },
  { path: "/connections", label: "Connections", icon: Link2 },
  { path: "/voice", label: "Ask Ayllin", icon: AudioLines },
] as const;
export const sourceNames: Record<string, string> = {
  gmail: "Gmail",
  outlook: "Outlook",
  canvas: "Canvas",
  linkedin: "LinkedIn",
};
