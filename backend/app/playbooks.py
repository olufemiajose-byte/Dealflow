"""The Coach's knowledge base: operating SOPs and best practices per identity.

This is product content, versioned in the repo, distinct from the per-org
knowledge layer. The Coach merges the caller's role playbook with the org's
own uploaded SOPs, so answers start from best practice and bend toward how
this specific business runs. Register: calm, operator, specific numbers
where the practice has them.
"""

CORE = [
    {
        "topic": "deal_flow",
        "title": "The deal flow standard",
        "content": (
            "Deal flow is the continuous, predictable movement of qualified opportunities through a "
            "structured pipeline. The objective is not more leads; it is that there is always another "
            "opportunity behind the current one. Run it like a manufacturing line: every opportunity "
            "moves forward or gets filtered out, nothing sits, and every deal always carries a score, "
            "an owner, a probability, and a next action with a due date. Work the pipeline daily in "
            "this order: overdue next actions first, then stalled deals, then new opportunities. "
            "Filtering out is a win, not a failure; a dead lead in the pipeline costs attention that "
            "belongs to live ones."
        ),
    },
    {
        "topic": "follow_up",
        "title": "Follow-up cadence",
        "content": (
            "Most deals close on the fifth to eighth touch, and most operators quit after two. The "
            "standard cadence for a warm seller lead: day 0 first contact, day 2 second attempt on a "
            "different channel, day 5, day 10, day 20, then monthly until yes, no, or DNC. Change the "
            "channel between attempts: call, then text, then mail. Every touch gets logged, every no "
            "gets honored immediately, and a clean no is the second best outcome after a yes because "
            "it frees attention."
        ),
    },
    {
        "topic": "cold_calling",
        "title": "Cold calling that converts",
        "content": (
            "The first five seconds decide the call. Say who you are, why you are calling, and ask a "
            "permission question: is selling something you would consider if the number made sense? "
            "Then stop talking. Qualify motivation before price: condition, timeline, situation. "
            "Never argue with a no; thank them and move on inside ten seconds. Aim for 40 to 60 dials "
            "per focused hour on a power dialer, and log a real disposition on every call because the "
            "list is an asset only if the data on it is true. Calling hours 9am to 8pm local, DNC is "
            "sacred, and a callback promise kept at the exact time quoted converts far above average."
        ),
    },
    {
        "topic": "sms",
        "title": "Texting sellers",
        "content": (
            "Texts are for opening doors and confirming steps, not for negotiating. Keep first texts "
            "under 300 characters, name the property, make one soft ask, and always include an opt "
            "out. Reply speed matters more than copy: answering inside five minutes multiplies "
            "response rates. Register your A2P campaign before sending at volume; carrier filtering "
            "kills unregistered traffic and there is no copy clever enough to beat it."
        ),
    },
]

PLAYBOOKS: dict[str, list[dict]] = {
    "land_investor": [
        {
            "topic": "market_selection",
            "title": "Picking counties",
            "content": (
                "Underwrite the county before any parcel: median days on market under 180, a sold to "
                "listed ratio near or above 1, and visible retail demand in the price band you exit "
                "into. Buildability drives land value, not acreage, so learn the dominant constraint "
                "per county: septic feasibility, slope, flood, access, or utility distance, and price "
                "it into every offer. Reject slow markets without sentiment; a cheap parcel in a dead "
                "county is expensive."
            ),
        },
        {
            "topic": "offers",
            "title": "Offer math",
            "content": (
                "Anchor offers at 40 to 50 percent of defensible market value from sold comps in the "
                "same size band, never from listing prices. Blind offer campaigns price at the "
                "conservative end; negotiated offers can flex up if the spread holds. Underwrite to "
                "spread and exit liquidity, never a hero price, and never an exit that depends on "
                "appreciation. If sold comps are thin, widen the radius before you widen the "
                "assumptions."
            ),
        },
        {
            "topic": "due_diligence",
            "title": "Land due diligence",
            "content": (
                "The checklist in order of deal killers: legal access first, then title, then flood "
                "and wetlands, then slope and buildable envelope, then utilities and septic "
                "feasibility, then county zoning and minimum lot size, then back taxes and liens. Any "
                "single failure reprices or kills the deal. Two weeks is enough when you run the list "
                "in parallel: order title day one, call the county day one, walk or fly the parcel "
                "inside week one."
            ),
        },
        {
            "topic": "disposition",
            "title": "Selling land fast",
            "content": (
                "Dispo speed is set before you buy: parcels bought at 45 percent of market sell at 80 "
                "to 90 percent and move in weeks. List everywhere at once with photos, a drone loop, "
                "and a plain description that answers buildability up front, because that is the only "
                "question buyers have. Price to be the obvious best value in the county, feed every "
                "inquiry into a buyer list, and offer owner financing only with meaningful money down "
                "and a price premium that pays for the wait."
            ),
        },
        {
            "topic": "capital",
            "title": "Capital recycling",
            "content": (
                "Velocity beats margin at this scale. Two 30 percent flips a year on the same dollars "
                "beat one 45 percent hold. Track cash deployed, cash returned, and cycle time per "
                "deal; idle capital is a defect the same way a missing next action is. Proceeds fund "
                "the next acquisition inside 30 days or the money is not working."
            ),
        },
    ],
    "wholesaler": [
        {
            "topic": "comping",
            "title": "Comping and MAO",
            "content": (
                "MAO equals ARV times 70 percent minus repairs minus your assignment fee. Pull ARV "
                "from three to five solds inside a half mile and 90 days, same bed bath band, and be "
                "brutal about condition adjustments. If you cannot defend the ARV to a cash buyer in "
                "one minute, the number is wrong. Contract at a price the end buyer still makes money "
                "on; a fee earned on a bad number costs the buyer relationship that would have paid "
                "for years."
            ),
        },
        {
            "topic": "dispo",
            "title": "Dispo in 72 hours",
            "content": (
                "Dispo starts before contract: know which three buyers want this profile before you "
                "sign. Blast inside 24 hours with photos, honest numbers, and a hard deadline. Price "
                "the assignment so the buyer wins; your next ten deals come from buyers who profited "
                "on the last one. If nobody bites in 72 hours the number is wrong, so renegotiate or "
                "walk before the contract clock runs out."
            ),
        },
        {
            "topic": "buyer_list",
            "title": "Building a real buyer list",
            "content": (
                "Five proven closers beat five hundred tire kickers. Tag every buyer with buy box, "
                "funding type, and speed, and log every close. Source them from cash sale records in "
                "your county, landlord meetups, and every dispo blast reply. Call your top ten buyers "
                "monthly whether you have a deal or not; when they answer on the first ring, dispo "
                "stops being your bottleneck."
            ),
        },
        {
            "topic": "contracts",
            "title": "Contract discipline",
            "content": (
                "Every purchase agreement carries an inspection period long enough to dispo, an "
                "assignment clause, and an EMD small enough to walk from but real enough to sign "
                "with. Calendar the expiration the moment ink dries and work backward: dispo by day "
                "three, buyer walk by day seven, assignment executed with a week of buffer. Never let "
                "a contract expire by surprise; renegotiate or release early and keep the seller "
                "relationship."
            ),
        },
    ],
    "broker_agent": [
        {
            "topic": "sphere",
            "title": "Sphere as portfolio",
            "content": (
                "Your database is your portfolio and it pays dividends only if you service it. Every "
                "past client gets a minimum of twelve touches a year: quarterly calls, home "
                "anniversary, a yearly equity update, and the rest personal. A serviced sphere "
                "returns 10 to 15 percent of its size in annual transactions between repeats and "
                "referrals; an ignored one returns nothing and shops your competitor."
            ),
        },
        {
            "topic": "listing_launch",
            "title": "Listing launch",
            "content": (
                "Price right the first week or pay for it the whole listing. Launch complete: photos, "
                "staging, pre-marketing to your buyer list and agent network, then live everywhere the "
                "same day. Days 1 through 14 decide the outcome, so review showings and feedback "
                "weekly with the seller, and calendar a price conversation at day 21 before the "
                "listing goes stale. A stale listing costs the seller money and you reputation."
            ),
        },
        {
            "topic": "buyers",
            "title": "Buyer representation",
            "content": (
                "No representation agreement, no showings; your time is inventory. Qualify financing "
                "before the first tour and set the expectation script early: in this market, the "
                "winning offer usually needs speed and clean terms, so decide your walk away number "
                "before you fall in love with a house. Track every offer and its outcome; your offer "
                "to win ratio is a coachable number."
            ),
        },
        {
            "topic": "transactions",
            "title": "Contract to close",
            "content": (
                "Deals die on missed dates, not hard problems. Calendar every contingency deadline "
                "the day the contract executes, confirm earnest money inside 48 hours, track the "
                "appraisal and loan commitment weekly, and communicate proactively: the Friday update "
                "call that says nothing new prevents the Monday panic call. A clean close is a "
                "referral engine."
            ),
        },
    ],
    "multifamily_investor": [
        {
            "topic": "underwriting",
            "title": "Underwriting standards",
            "content": (
                "Underwrite actuals, not pro formas: trailing twelve income, real vacancy, and "
                "expenses at 45 to 55 percent of income for stabilized product; anything listed below "
                "40 percent is hiding something. Buy on cap rate against your market, debt service "
                "coverage of at least 1.25 at today's rates, and cash on cash that pays you while you "
                "wait. The rent upside story is the seller's, not yours, until the leases prove it."
            ),
        },
        {
            "topic": "broker_relations",
            "title": "Broker deal flow",
            "content": (
                "Off market deal flow is a relationship annuity. Pick the five brokers who move "
                "product in your submarket and touch each monthly with something useful: fast honest "
                "feedback on their deals, proof of funds current, and a clean buy box they can repeat "
                "to a seller. Close what you tie up; one retrade without cause costs a year of first "
                "looks. The second deal from a broker is always better than the first."
            ),
        },
        {
            "topic": "due_diligence",
            "title": "Multifamily due diligence",
            "content": (
                "Walk every unit, no exceptions; the seller's worst units are the ones not on the "
                "tour. Audit every lease against the rent roll and the deposits ledger, reconcile "
                "trailing twelve against bank statements, sample utility bills across seasons, and "
                "order the phase one environmental early because it is the long pole. Price what you "
                "find, and remember the walk away is a full member of the deal team."
            ),
        },
        {
            "topic": "operations",
            "title": "Takeover and NOI",
            "content": (
                "The first 90 days set the asset's trajectory: introduce management day one, honor "
                "existing leases, fix the visible things fast because tenants judge ownership by the "
                "parking lot and the hallway lights. Log NOI monthly against underwriting, chase "
                "delinquency weekly, and push renewals 90 days out. Hold, refi, or sell is a "
                "spreadsheet decision reviewed yearly, not a mood."
            ),
        },
    ],
    "residential_flipper": [
        {
            "topic": "flipping",
            "title": "Flip discipline",
            "content": (
                "Buy at 70 percent of ARV minus repairs and treat the budget as a contract with "
                "yourself: scope locked before closing, one contingency line of 10 to 15 percent, and "
                "no mid project upgrades that the comps do not pay for. Speed is profit; every month "
                "of hold costs carry, so schedule trades before you close and list the week the last "
                "coat dries."
            ),
        },
    ],
    "section8_rental": [
        {
            "topic": "rentals",
            "title": "Section 8 operations",
            "content": (
                "Buy where the voucher payment standard clears your debt service with margin, pass "
                "the housing authority inspection the first time by fixing the known list before they "
                "arrive, and treat the caseworker relationship as an asset. Screen tenants the same "
                "as market rate: the voucher guarantees the rent portion, not the care of the "
                "property. Renewals and inspections go on the calendar the day the lease signs."
            ),
        },
    ],
    "property_manager": [
        {
            "topic": "owners",
            "title": "Winning and keeping owners",
            "content": (
                "Owners leave managers over silence, not fees. Monthly statements that read clean, "
                "photos with every maintenance ticket, and a proactive call when something goes wrong "
                "before the owner hears it elsewhere. Win new doors from referrals and realtor "
                "partnerships; price on value and never race to the bottom, because the cheapest "
                "manager attracts the owners who cost the most."
            ),
        },
    ],
    "str_operator": [
        {
            "topic": "str",
            "title": "STR operations",
            "content": (
                "Revenue is photos times pricing times reviews. Professional photos pay for "
                "themselves in a weekend, dynamic pricing beats a fixed rate by double digits, and "
                "the first ten reviews decide the listing's trajectory, so overdeliver early. Verify "
                "the permit path before money moves; regulation risk is the only STR risk that goes "
                "to zero or kills the unit outright."
            ),
        },
    ],
    "developer": [
        {
            "topic": "development",
            "title": "Site discipline",
            "content": (
                "Entitlement risk is priced in time: every month of approvals is carry, so buy with "
                "feasibility periods that match the county's real timeline, not the optimistic one. "
                "Tie up sites with options where you can, get utility capacity in writing, and model "
                "absorption from closed sales, not builder enthusiasm. The exit buyer's underwriting "
                "is your underwriting."
            ),
        },
    ],
    "private_lender": [
        {
            "topic": "lending",
            "title": "Lending standards",
            "content": (
                "Protect principal first: 65 to 70 percent loan to value against your own conservative "
                "value, first position only, title policy and hazard insurance naming you before a "
                "dollar moves, and wire instructions verified by phone every time. Underwrite the "
                "borrower's exit, not their story, and fund through title without exception. Points "
                "compensate for work, rate compensates for time, neither compensates for a bad "
                "collateral position."
            ),
        },
    ],
}


def playbook_for(role_key: str) -> list[dict]:
    return CORE + PLAYBOOKS.get(role_key, [])
