"""The AI mailer and outreach builder.

Generates offer letters, postcards, and SMS structures with merge fields
(first_name, county, acreage, property_address). Copy bank derives from the
land-deal-engine seller archetypes: the analysis decides who is selling and
why, the outreach speaks to exactly that seller. External sending is a later
integration; pieces are stored on the campaign and drafts on the deal.

Copy register: calm, direct, operator. Periods and commas. No hype.
"""
from .anthropic_client import complete, ai_available

# Seller archetype copy bank (land-deal-engine methodology).
ARCHETYPES = {
    "general": {
        "label": "General land owner",
        "letter_paragraph": "Whatever your reason for considering a sale, taxes you would rather not keep paying, a parcel you never got around to using, or simply a good time to turn land into cash, we make it simple. Most of the owners we work with just wanted a fair offer and a clean, quick close, without agents, listings, or repairs.",
        "postcard_front": "Hi {first_name}, we would like to buy your land in {county} County. We pay cash, close in about a week, and cover all the costs.",
        "postcard_back": "{first_name}, a real cash offer for the {county} County parcel is in the mail with this card. No fees, no agents, no repairs. We cover taxes and title. Sign it, or just call and we will handle the rest.",
        "sms": "Hi {first_name}, this is about your land in {county} County ({acreage} acres). We buy land for cash and cover all closing costs. Would you consider an offer on {property_address}? Reply YES for a number or STOP to opt out.",
    },
    "absentee": {
        "label": "Absentee / out-of-state owner",
        "letter_paragraph": "Owning land several states away can quietly cost you year after year. Property taxes, the occasional notice in the mail, and a parcel you rarely get to visit or use. Many of the owners we work with simply decided it was time to turn an idle asset into cash they can put to work somewhere that matters more to them. If that sounds familiar, this may be the right moment to let it go cleanly.",
        "postcard_front": "Hi {first_name}, we would like to buy your land in {county} County, even from out of state. Cash, about a week to close, and we cover everything.",
        "postcard_back": "{first_name}, a real cash offer for the {county} County parcel is in the mail with this card. No fees, no agents, no repairs. We cover taxes and title. Sign it, or just call and we will handle the rest.",
        "sms": "Hi {first_name}, you own {acreage} acres in {county} County but live out of the area. We buy land for cash and handle everything remotely. Open to an offer? Reply YES or STOP to opt out.",
    },
    "heirs": {
        "label": "Heirs / inherited land",
        "letter_paragraph": "Land that comes to a family through an estate often ends up shared among several people who never planned to own it together. The taxes still come due, decisions are hard to coordinate, and no one is quite sure who should carry it. We work with families in exactly this spot and make the sale simple, handling the details so an inherited parcel can become straightforward cash to divide as you see fit.",
        "postcard_front": "Hi {first_name}, about the inherited land. We would like to buy the parcel in {county} County. We handle the taxes and title, pay cash, and close in about a week.",
        "postcard_back": "{first_name}, a real cash offer for the inherited {county} County land is enclosed. We handle the taxes, the title, and the paperwork. If the family is ready to let it go simply, just sign or give me a call.",
        "sms": "Hi {first_name}, regarding the inherited land in {county} County. We buy family parcels for cash and handle all the estate paperwork. Interested in an offer? Reply YES or STOP to opt out.",
    },
    "tax-delinquent": {
        "label": "Tax-delinquent owner",
        "letter_paragraph": "When property taxes fall behind, the notices pile up and the clock starts to feel heavier than the land is worth. Before that situation forces a county sale on someone else's terms, there is usually a cleaner way out. We can purchase the parcel quickly, settle the reasonable back taxes as part of the closing, and put cash in your hands instead of letting the debt decide the outcome.",
        "postcard_front": "Hi {first_name}, let us settle this cleanly. We can take the {county} County parcel off your hands before the back taxes grow. We pay cash and settle the taxes at closing.",
        "postcard_back": "{first_name}, before the taxes decide this for you, there is a clean way out. We buy the {county} County parcel, settle the back taxes, and close fast. Sign the enclosed offer or call me direct.",
        "sms": "Hi {first_name}, about the {county} County parcel with taxes owing. We pay cash and settle back taxes at closing so you walk away clean. Want a number? Reply YES or STOP to opt out.",
    },
    "failed-buildability": {
        "label": "Failed-buildability owner",
        "letter_paragraph": "Plenty of good land never ends up buildable, whether the soil would not pass, access never came together, or the slope made it impractical. That does not make the parcel worthless, it just makes it the kind of property most buyers walk away from. We see real value in land like this and are glad to make a fair, straightforward offer so it stops being something you hold and pay on with no path forward.",
        "postcard_front": "Hi {first_name}, that lot still has value. Even if the {county} County lot never penciled out to build, we will buy it as-is. Cash, about a week, costs covered.",
        "postcard_back": "{first_name}, even if it will not build, the {county} County lot is worth a fair cash offer, enclosed. We buy it as-is, cover taxes and title, and close fast. Sign it or call me direct.",
        "sms": "Hi {first_name}, even if the {county} County lot never worked out to build on, we will buy it as-is for cash. Want an offer on {property_address}? Reply YES or STOP to opt out.",
    },
    "distressed": {
        "label": "Disaster / economically distressed owner",
        "letter_paragraph": "When land has been hit by a storm, a flood, or simply a stretch of hard timing, holding onto it can take more than it gives back. Waiting on programs and approvals drags on, and the carrying costs keep coming. We buy parcels in exactly this condition, as-is, and close on our own funds in days rather than months, so you can move forward with certainty instead of waiting on someone else's timeline.",
        "postcard_front": "Hi {first_name}, a faster way forward. Instead of waiting on a slow process for your {county} County parcel, we will pay cash and close in days, as-is. We cover the costs.",
        "postcard_back": "{first_name}, instead of waiting on a slow process, here is a clean cash offer for the {county} County parcel, as-is. We close in days, not months, and cover the costs. Sign it or call me direct.",
        "sms": "Hi {first_name}, we buy {county} County parcels as-is, close in days on our own funds, and cover the costs. Open to an offer? Reply YES or STOP to opt out.",
    },
    "legacy-large-tract": {
        "label": "Legacy / large-tract holder",
        "letter_paragraph": "A large tract held for many years is a different kind of asset, and it deserves a buyer who understands what they are looking at rather than a number pulled off a website. We work directly with longtime owners of substantial acreage, do our own work on the parcel, and bring a serious, defensible offer. If the time is approaching to convert a legacy holding into liquidity, we would value the chance to talk.",
        "postcard_front": "Hi {first_name}, about your acreage. We would like to make a serious offer on your acreage in {county} County. We buy directly, close on our own funds, and keep it simple.",
        "postcard_back": "{first_name}, the {county} County acreage deserves a serious, defensible offer from a buyer who knows large tracts. We do our own work and close on our own funds. The enclosed is a real number. Call me direct and let us talk.",
        "sms": "Hi {first_name}, about the {acreage} acres in {county} County. We work directly with longtime owners and bring serious, defensible offers. Worth a conversation? Reply YES or STOP to opt out.",
    },
}

OFFER_LETTER_TEMPLATE = """Dear {first_name},

I am writing about your {acreage} acre parcel in {county} County{property_line}.

{archetype_paragraph}

Here is how we work. We buy directly, with no agents and no listing. We pay cash, cover the closing costs and the title work, and close on your timeline, usually inside two weeks. The offer is real and it is signed. If the number works, sign and return the enclosed agreement, or call and we will walk through it together.

If the timing is not right, keep this letter. Land does not move fast, and the offer stands.

With respect,

{sender_name}
{org_name}
"""


def build_pieces(org_name: str, sender_name: str, archetype: str, county: str, state: str, piece_types: list[str]) -> list[dict]:
    arch = ARCHETYPES.get(archetype, ARCHETYPES["general"])
    pieces = []
    if "offer_letter" in piece_types:
        body = OFFER_LETTER_TEMPLATE.format(
            first_name="{first_name}",
            acreage="{acreage}",
            county=county or "{county}",
            property_line=" at {property_address}",
            archetype_paragraph=arch["letter_paragraph"],
            sender_name=sender_name,
            org_name=org_name,
        )
        pieces.append({
            "type": "offer_letter",
            "archetype": archetype,
            "merge_fields": ["first_name", "acreage", "county", "property_address", "offer_amount"],
            "body": body,
        })
    if "postcard" in piece_types:
        pieces.append({
            "type": "postcard",
            "archetype": archetype,
            "merge_fields": ["first_name", "county"],
            "front": arch["postcard_front"].replace("{county}", county or "{county}"),
            "back": arch["postcard_back"].replace("{county}", county or "{county}"),
        })
    if "sms" in piece_types:
        pieces.append({
            "type": "sms",
            "archetype": archetype,
            "merge_fields": ["first_name", "county", "acreage", "property_address"],
            "body": arch["sms"].replace("{county}", county or "{county}"),
        })
    return pieces


def draft_follow_up(org_id: str, deal: dict) -> str:
    """A follow-up draft for a stalled deal. AI-phrased when available,
    template otherwise. Saved for approval, never sent automatically."""
    first = deal.get("contact_first") or "there"
    base = (
        f"Hi {first},\n\n"
        f"Following up on {deal['title']}. Last time we spoke you were weighing your options, "
        f"and I want to keep this simple for you. The offer still stands, the terms have not changed, "
        f"and we can close on your timeline.\n\n"
        f"If the answer is no, that is completely fine, just tell me and I will close the file. "
        f"If you have questions, call or reply here and I will walk you through it.\n\n"
        f"Thank you."
    )
    if not ai_available():
        return base
    result = complete(
        org_id, str(deal["owner_user_id"]),
        system=(
            "You draft short follow-up messages for a real estate operator. "
            "Calm, direct, operator register. No hype. Periods and commas only, never em dashes or en dashes. "
            "Under 120 words. Output only the message body."
        ),
        messages=[{"role": "user", "content": f"Draft a follow-up for this stalled deal: {deal['title']}. Contact first name: {first}. Stage: {deal['stage']}. Give the seller an easy yes and an easy no."}],
        tier="drafting",
        max_tokens=400,
    )
    return result["text"] or base
