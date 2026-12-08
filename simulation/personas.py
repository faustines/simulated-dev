"""Simulated people who use the CRM. QA uses them for UAT; scenarios use them as actors."""
from dataclasses import dataclass

from crm.security import ADMIN, CSM, FINANCE, MARKETING, SALES_MANAGER, SALES_REP, VP_SALES, User


@dataclass(frozen=True)
class Persona:
    key: str
    name: str
    role: str
    title: str
    region: str
    goal: str

    @property
    def user(self) -> User:
        return User(self.name, self.role, self.region)


PERSONAS = {p.key: p for p in (
    Persona("maya", "Maya Chen", MARKETING, "Marketing Ops Manager", "NA",
            "Good leads reach the right rep immediately and duplicates are blocked."),
    Persona("raj", "Raj Patel", SALES_REP, "Account Executive", "NA",
            "Convert a qualified lead and send a correct quote in minutes."),
    Persona("ana", "Ana Souza", SALES_REP, "Account Executive", "NA",
            "Share the NA lead flow fairly with Raj."),
    Persona("elena", "Elena Rossi", SALES_MANAGER, "Sales Manager", "NA",
            "Approve only the discounts that need me; see an honest pipeline."),
    Persona("victor", "Victor Osei", VP_SALES, "VP Sales", "NA",
            "Control big discounts and trust the forecast and win rate."),
    Persona("sam", "Sam Rivera", CSM, "Customer Success Manager", "NA",
            "Never miss a renewal; save at-risk customers before they leave."),
    Persona("fatima", "Fatima Al-Sayed", FINANCE, "Revenue Operations Lead", "NA",
            "ARR, contract dates and termination fees are right to the cent."),
    Persona("grace", "Grace Kim", ADMIN, "CRM Administrator", "NA",
            "Migrate legacy data without loss and keep a full audit trail."),
)}


def user(key: str) -> User:
    return PERSONAS[key].user
