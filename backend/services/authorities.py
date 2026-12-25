"""
SwachhLoop SI — Higher Authorities a Citizen Can Contact
==========================================================
Shown to the citizen when a report is overdue. SwachhLoop never contacts them
itself. Only numbers that work for all of Keralam belong here; numbers of one
city or panchayat need local bodies first. Check them again from time to time.

Checked on 2026-12-25:
  8078066060     palamelpanchayat.lsgkerala.gov.in/en/node/45
                 moodadipanchayat.lsgkerala.gov.in/en/node/75
  1800 425 0238  kswmp.org/?p=409
  1969           sbmurban.org/about-sbm-urban
  9446700800     thalavoorpanchayat.lsgkerala.gov.in/en/node/46
"""

from pydantic import BaseModel


class AuthorityContact(BaseModel):
    name: str
    purpose: str
    channel: str  # "WhatsApp" or "Call"
    number: str
    link: str


# The first one is also named in the overdue notification.
HIGHER_AUTHORITIES = [
    AuthorityContact(
        name="Local Self Government Department",
        purpose="Delays by any panchayat, municipality or corporation",
        channel="WhatsApp", number="8078066060", link="https://wa.me/918078066060",
    ),
    AuthorityContact(
        name="Solid Waste Management Project (KSWMP)",
        purpose="Waste complaints in cities and towns, toll-free",
        channel="Call", number="1800 425 0238", link="tel:18004250238",
    ),
    AuthorityContact(
        name="Swachhata national helpline",
        purpose="Swachh Bharat Mission in cities and towns",
        channel="Call", number="1969", link="tel:1969",
    ),
    AuthorityContact(
        name="Waste-Free New Keralam",
        purpose="To report someone dumping or burning waste, with a photo",
        channel="WhatsApp", number="9446700800", link="https://wa.me/919446700800",
    ),
]
