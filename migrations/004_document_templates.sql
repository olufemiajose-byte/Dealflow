-- Seeded document templates. Contracts live inside the pillars, matched to
-- role. org_id null marks a global seed; users can upload their own, which
-- take precedence. Merge fields draw from deal, property, contact, owner
-- (the deal's owning user), and org records, plus {{today}}.

-- Land investor ---------------------------------------------------------------

insert into document_templates (role_key, doc_type, title, body_template) values
('land_investor', 'offer_letter', 'Land Offer Letter', $tpl$Dear {{contact.first_name}},

I am writing about your {{property.acreage}} acre parcel in {{property.county}} County (parcel {{property.apn}}).

Whatever your reason for considering a sale, taxes you would rather not keep paying, a parcel you never got around to using, or simply a good time to turn land into cash, we make it simple. We buy directly, with no agents and no listing. We pay cash, cover the closing costs and the title work, and close on your timeline, usually inside two weeks.

Our offer for the parcel: ${{deal.value}}.

The offer is real and it is signed. If the number works, sign and return the enclosed agreement, or call and we will walk through it together. If the timing is not right, keep this letter. Land does not move fast, and the offer stands.

With respect,

{{owner.full_name}}
{{org.name}}
{{today}}$tpl$),

('land_investor', 'purchase_agreement', 'Land Purchase Agreement', $tpl$# VACANT LAND PURCHASE AGREEMENT

This Purchase Agreement (the "Agreement") is made as of {{today}} between:

SELLER: {{contact.first_name}} {{contact.last_name}}, of {{contact.mailing_address}}
BUYER: {{org.name}}, or assigns

## 1. Property
Seller agrees to sell and Buyer agrees to buy the real property located in {{property.county}} County, {{property.state}}, known as APN {{property.apn}}, approximately {{property.acreage}} acres, situated at or near {{property.address}} (the "Property"), together with all rights and appurtenances.

## 2. Purchase Price
The total purchase price is ${{deal.value}}, payable in cash or certified funds at closing.

## 3. Closing
Closing shall occur within 30 days of the Effective Date at a title company or attorney of Buyer's choosing. Buyer pays all ordinary closing costs and title fees. Seller delivers marketable title by general or special warranty deed, free of liens.

## 4. Due Diligence
Buyer has 21 days from the Effective Date to inspect the Property, including access, title, flood, wetlands, slope, utilities, and county approvals. Buyer may terminate for any reason within this period and any earnest money is returned.

## 5. Taxes and Prorations
Property taxes are prorated to the date of closing. Delinquent taxes, if any, are paid from Seller's proceeds at closing.

## 6. Entire Agreement
This Agreement is the entire agreement of the parties and binds their heirs, successors, and assigns. Time is of the essence.

SELLER: ______________________________  Date: ____________
{{contact.first_name}} {{contact.last_name}}

BUYER: _______________________________  Date: ____________
{{owner.full_name}}, {{org.name}}$tpl$),

('land_investor', 'dd_checklist', 'Land Due Diligence Checklist', $tpl$# Due Diligence: {{deal.title}}
Parcel {{property.apn}}, {{property.county}} County, {{property.state}}. {{property.acreage}} acres.

## Access
- [ ] Legal access confirmed (deeded, not permissive)
- [ ] Physical access walked or verified on imagery

## Legal and Title
- [ ] Title search ordered and reviewed
- [ ] Liens, judgments, and back taxes quantified
- [ ] Easements and restrictions reviewed

## Flood
- [ ] FEMA flood zone checked (current: {{property.flood_zone}})

## Wetlands
- [ ] NWI overlay reviewed
- [ ] County environmental health consulted if flagged

## Slope
- [ ] Slope and topography reviewed (flag: {{property.slope_flag}})
- [ ] Buildable envelope identified

## Utilities
- [ ] Power at road confirmed
- [ ] Water source determined (public or well)
- [ ] Septic feasibility assessed

## County and Zoning
- [ ] Zoning district and permitted uses confirmed
- [ ] Minimum lot size and setbacks verified
- [ ] Road and subdivision requirements understood

Completed by {{owner.full_name}}, {{org.name}}$tpl$),

('land_investor', 'transaction_checklist', 'Land Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}

- [ ] Executed agreement delivered to title company
- [ ] Earnest money receipted
- [ ] Contract expiration calendared
- [ ] Title commitment reviewed
- [ ] Due diligence checklist completed
- [ ] Closing date confirmed with all parties
- [ ] Settlement statement reviewed against the agreement
- [ ] Deed recorded and confirmation received
- [ ] Deal outcome logged and lesson recorded

{{org.name}} | prepared {{today}}$tpl$);

-- Wholesaler -------------------------------------------------------------------

insert into document_templates (role_key, doc_type, title, body_template) values
('wholesaler', 'purchase_agreement', 'Wholesale Purchase Agreement', $tpl$# REAL ESTATE PURCHASE AGREEMENT

Effective {{today}}, between SELLER {{contact.first_name}} {{contact.last_name}} and BUYER {{org.name}}, or assigns.

## 1. Property
The property at {{property.address}}, {{property.city}}, {{property.state}} {{property.zip}} (APN {{property.apn}}).

## 2. Price and Terms
Purchase price: ${{deal.value}}, cash at closing. Buyer may assign this Agreement; assignment releases no obligation until closing funds.

## 3. Closing and Possession
Closing within 30 days at Buyer's title company. Possession at closing.

## 4. Inspection
Buyer has 14 days to inspect and may terminate within that period for any reason.

## 5. Marketing Rights
Seller grants Buyer the right to market the Property to prospective end buyers and to show it with reasonable notice during the contract period.

SELLER: ______________________________  Date: ____________
BUYER: {{owner.full_name}}, {{org.name}}  Date: ____________$tpl$),

('wholesaler', 'assignment_contract', 'Assignment of Contract', $tpl$# ASSIGNMENT OF REAL ESTATE PURCHASE AGREEMENT

This Assignment is made {{today}} by {{org.name}} ("Assignor") in favor of ______________________ ("Assignee").

## 1. The Contract
Assignor holds buyer's interest in the Purchase Agreement dated ____________ with {{contact.first_name}} {{contact.last_name}} for the property at {{property.address}}, {{property.city}}, {{property.state}} (APN {{property.apn}}).

## 2. Assignment Fee
Assignee pays Assignor an assignment fee of ${{deal.value}}, earned and payable at closing, in consideration for the assignment of all rights and obligations under the Contract.

## 3. Assumption
Assignee assumes all buyer obligations under the Contract, including the closing date, and closes with the Seller's title company as scheduled.

## 4. No Further Liability
Upon closing and payment of the fee, Assignor holds no further interest in the Contract or the property.

ASSIGNOR: {{owner.full_name}}, {{org.name}}  Date: ____________
ASSIGNEE: ______________________________  Date: ____________$tpl$),

('wholesaler', 'transaction_checklist', 'Wholesale Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}

- [ ] Purchase agreement fully executed
- [ ] Contract expiration calendared with buffer
- [ ] Title opened, earnest money receipted
- [ ] Comp packet and photos assembled
- [ ] Deal blasted to buyer list
- [ ] Showings scheduled
- [ ] Assignment executed with end buyer
- [ ] Assignment fee confirmed on settlement statement
- [ ] Closing confirmed, fee collected
- [ ] Outcome and lesson logged

{{org.name}} | prepared {{today}}$tpl$);

-- Broker / Agent ---------------------------------------------------------------

insert into document_templates (role_key, doc_type, title, body_template) values
('broker_agent', 'listing_checklist', 'Listing Launch Checklist', $tpl$# Listing Launch: {{deal.title}}

Client: {{contact.first_name}} {{contact.last_name}}
Property: {{property.address}}, {{property.city}}, {{property.state}}
List price: ${{deal.value}}

- [ ] Listing agreement signed
- [ ] Comparative market analysis delivered
- [ ] Photos and media scheduled
- [ ] MLS entry drafted and proofed
- [ ] Sign and lockbox placed
- [ ] Launch marketing scheduled (sphere, social, mail)
- [ ] Showing feedback loop set
- [ ] Price review calendared for day 21

{{owner.full_name}} | {{org.name}} | {{today}}$tpl$),

('broker_agent', 'buyer_checklist', 'Buyer Representation Checklist', $tpl$# Buyer File: {{deal.title}}

Client: {{contact.first_name}} {{contact.last_name}}

- [ ] Buyer representation agreement signed
- [ ] Pre-approval or proof of funds on file
- [ ] Search criteria documented
- [ ] Showing cadence agreed
- [ ] Offer strategy discussed (escalation, contingencies)
- [ ] Offer submitted and tracked
- [ ] Negotiation positions documented

{{owner.full_name}} | {{org.name}} | {{today}}$tpl$),

('broker_agent', 'transaction_checklist', 'Contract-to-Close Checklist', $tpl$# Transaction: {{deal.title}}

Contract price: ${{deal.value}}
Client: {{contact.first_name}} {{contact.last_name}}

- [ ] Executed contract delivered to all parties
- [ ] Earnest money deposited and receipted
- [ ] Contingency deadlines calendared
- [ ] Inspections scheduled and completed
- [ ] Repair negotiations documented
- [ ] Appraisal ordered and tracked
- [ ] Loan commitment tracked to deadline
- [ ] Clear to close confirmed
- [ ] Final walkthrough completed
- [ ] Settlement statement reviewed, commission confirmed
- [ ] Keys delivered, closing gift sent
- [ ] Client moved to long-term nurture

{{owner.full_name}} | {{org.name}} | {{today}}$tpl$);

-- Multifamily ------------------------------------------------------------------

insert into document_templates (role_key, doc_type, title, body_template) values
('multifamily_investor', 'loi', 'Letter of Intent to Purchase', $tpl$# LETTER OF INTENT

{{today}}

Re: {{property.address}}, {{property.city}}, {{property.state}} ({{deal.title}})

This Letter of Intent outlines the terms under which {{org.name}} ("Buyer") proposes to purchase the referenced property from {{contact.first_name}} {{contact.last_name}} ("Seller"). This LOI is non-binding except for the exclusivity and confidentiality provisions.

## Proposed Terms
Purchase price: ${{deal.value}}
Earnest money: 1 percent of purchase price, deposited on PSA execution
Due diligence period: 45 days from PSA execution
Financing period: 60 days
Closing: 30 days after expiration of the financing period

## Due Diligence
Seller will deliver trailing twelve month operating statements, current rent roll, all leases, service contracts, and utility records within 5 business days of PSA execution.

## Exclusivity
Seller agrees not to market the property or negotiate with other parties for 30 days from acceptance of this LOI.

We are prepared to move directly to contract. This offer reflects our underwriting of current income and expenses at today's market, not projections.

{{owner.full_name}}
{{org.name}}$tpl$),

('multifamily_investor', 'dd_checklist', 'Multifamily Due Diligence Checklist', $tpl$# Due Diligence: {{deal.title}}

## Financial Audit
- [ ] Trailing twelve months statements reconciled
- [ ] Rent roll audited against leases
- [ ] Delinquency report reviewed
- [ ] Utility bills sampled across seasons
- [ ] Tax assessment and appeal history reviewed
- [ ] Insurance loss runs obtained

## Physical
- [ ] Every unit walked and conditioned
- [ ] Roof, mechanicals, and structure inspected
- [ ] Deferred maintenance priced
- [ ] Environmental phase one ordered

## Lease Audit
- [ ] Every lease read and abstracted
- [ ] Security deposit ledger reconciled
- [ ] Month-to-month exposure quantified

{{owner.full_name}} | {{org.name}} | {{today}}$tpl$),

('multifamily_investor', 'transaction_checklist', 'Multifamily Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}

- [ ] PSA executed, earnest money deposited
- [ ] Due diligence checklist completed
- [ ] Lender engaged, application submitted
- [ ] Appraisal and PCA ordered
- [ ] Loan commitment tracked
- [ ] Insurance bound effective at closing
- [ ] Closing statement reviewed against PSA
- [ ] Tenant notification letters prepared
- [ ] Management transition plan set for day one
- [ ] Outcome and lesson logged

{{org.name}} | prepared {{today}}$tpl$);

-- Light roles: generic templates ----------------------------------------------

insert into document_templates (role_key, doc_type, title, body_template) values
('residential_flipper', 'purchase_agreement', 'Purchase Agreement', $tpl$# REAL ESTATE PURCHASE AGREEMENT

Effective {{today}}, between SELLER {{contact.first_name}} {{contact.last_name}} and BUYER {{org.name}}, or assigns, for the property at {{property.address}}, {{property.city}}, {{property.state}} (APN {{property.apn}}).

Price: ${{deal.value}} cash. Closing within 30 days at Buyer's title company. 14 day inspection period; Buyer may terminate within it for any reason. Taxes prorated at closing.

SELLER: ____________________  BUYER: {{owner.full_name}}, {{org.name}}$tpl$),
('residential_flipper', 'scope_of_work', 'Rehab Scope of Work', $tpl$# Scope of Work: {{deal.title}}
Property: {{property.address}}

## Exterior
- [ ] Roof
- [ ] Siding and paint
- [ ] Landscaping and curb appeal

## Interior
- [ ] Kitchen
- [ ] Bathrooms
- [ ] Flooring
- [ ] Paint
- [ ] Fixtures and hardware

## Systems
- [ ] Electrical
- [ ] Plumbing
- [ ] HVAC

Budget: ${{deal.value}} | Prepared {{today}} by {{owner.full_name}}$tpl$),
('residential_flipper', 'transaction_checklist', 'Flip Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}
- [ ] Inspection scheduled
- [ ] Rehab budget finalized
- [ ] Funding confirmed
- [ ] Insurance (builder's risk) quoted
- [ ] Closing confirmed
{{org.name}} | {{today}}$tpl$),

('section8_rental', 'purchase_agreement', 'Purchase Agreement', $tpl$# REAL ESTATE PURCHASE AGREEMENT

Effective {{today}}, between SELLER {{contact.first_name}} {{contact.last_name}} and BUYER {{org.name}} for {{property.address}}, {{property.city}}, {{property.state}}.

Price: ${{deal.value}}. Closing within 30 days. 14 day inspection period. Existing leases and deposits transfer at closing with a full rent roll.

SELLER: ____________________  BUYER: {{owner.full_name}}, {{org.name}}$tpl$),
('section8_rental', 'lease_checklist', 'Lease-Up Checklist', $tpl$# Lease-Up: {{deal.title}}
- [ ] Make-ready completed
- [ ] Housing authority inspection scheduled
- [ ] Fair market rent confirmed
- [ ] Listing posted
- [ ] Applicants screened
- [ ] Lease executed, deposits collected
- [ ] HAP contract executed
{{org.name}} | {{today}}$tpl$),
('section8_rental', 'transaction_checklist', 'Rental Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}
- [ ] Inspection completed
- [ ] Financing confirmed
- [ ] Insurance bound
- [ ] Make-ready cost estimated
- [ ] Closing confirmed
{{org.name}} | {{today}}$tpl$),

('property_manager', 'management_agreement', 'Property Management Agreement', $tpl$# PROPERTY MANAGEMENT AGREEMENT

Effective {{today}}, between OWNER {{contact.first_name}} {{contact.last_name}} and MANAGER {{org.name}} for the property at {{property.address}}, {{property.city}}, {{property.state}}.

## Services
Manager will market vacancies, screen tenants, execute leases, collect rents, coordinate maintenance, and remit owner statements monthly.

## Compensation
Management fee: {{deal.value}} percent of collected rents, plus agreed leasing fees. No fee on vacant months.

## Term
Twelve months, renewing annually, terminable by either party with 30 days written notice.

OWNER: ____________________  MANAGER: {{owner.full_name}}, {{org.name}}$tpl$),
('property_manager', 'transaction_checklist', 'Owner Onboarding Checklist', $tpl$# Onboarding: {{deal.title}}
- [ ] Management agreement countersigned
- [ ] Keys, leases, and deposit ledger collected
- [ ] Property inspected and photographed
- [ ] Tenants notified of management change
- [ ] Owner portal and disbursements set up
- [ ] Maintenance vendors assigned
{{org.name}} | {{today}}$tpl$),

('str_operator', 'purchase_agreement', 'Purchase Agreement', $tpl$# REAL ESTATE PURCHASE AGREEMENT
Effective {{today}}, between SELLER {{contact.first_name}} {{contact.last_name}} and BUYER {{org.name}} for {{property.address}}, {{property.city}}, {{property.state}}. Price: ${{deal.value}}. Closing within 30 days. 14 day inspection period covering condition and short-term rental permitting.
SELLER: ____________________  BUYER: {{owner.full_name}}, {{org.name}}$tpl$),
('str_operator', 'launch_checklist', 'Unit Launch Checklist', $tpl$# Launch: {{deal.title}}
- [ ] STR permit or registration confirmed
- [ ] Furnishing installed
- [ ] Professional photos shot
- [ ] Listing copy written
- [ ] Pricing rules configured
- [ ] Cleaning and turnover crew contracted
- [ ] Listing live
{{org.name}} | {{today}}$tpl$),
('str_operator', 'transaction_checklist', 'STR Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}
- [ ] Inspection completed
- [ ] Permit path confirmed with jurisdiction
- [ ] Financing confirmed
- [ ] Insurance (STR policy) quoted
- [ ] Closing confirmed
{{org.name}} | {{today}}$tpl$),

('developer', 'loi', 'Letter of Intent (Site Acquisition)', $tpl$# LETTER OF INTENT
{{today}}

Re: {{property.address}}, {{property.county}} County, {{property.state}} ({{property.acreage}} acres)

{{org.name}} proposes to acquire the referenced site from {{contact.first_name}} {{contact.last_name}} at ${{deal.value}}, subject to a 90 day feasibility period covering zoning, utilities, geotech, and entitlement path, and closing 30 days after feasibility. Non-binding except exclusivity for 45 days.

{{owner.full_name}}, {{org.name}}$tpl$),
('developer', 'dd_checklist', 'Site Feasibility Checklist', $tpl$# Feasibility: {{deal.title}}
- [ ] Zoning and density confirmed
- [ ] Survey ordered
- [ ] Geotech ordered
- [ ] Utility capacity letters requested
- [ ] Access and traffic reviewed
- [ ] Entitlement path and timeline mapped
- [ ] Pro forma updated with hard numbers
{{org.name}} | {{today}}$tpl$),
('developer', 'transaction_checklist', 'Site Contract-to-Close Checklist', $tpl$# Contract to Close: {{deal.title}}
- [ ] PSA executed, deposit posted
- [ ] Feasibility checklist completed
- [ ] Entitlement milestones calendared
- [ ] Closing confirmed
{{org.name}} | {{today}}$tpl$),

('private_lender', 'term_sheet', 'Loan Term Sheet', $tpl$# LOAN TERM SHEET
{{today}}

Borrower: {{contact.first_name}} {{contact.last_name}}
Collateral: {{property.address}}, {{property.city}}, {{property.state}}
Loan amount: ${{deal.value}}
Position: First lien deed of trust
Term: 12 months, interest only
Origination: 2 points at closing

Funding conditions: clear title, lender's title policy, hazard insurance naming lender, borrower entity documents, executed note and deed of trust. This term sheet is an indication of interest, not a commitment.

{{owner.full_name}}, {{org.name}}$tpl$),
('private_lender', 'transaction_checklist', 'Loan Funding Checklist', $tpl$# Funding: {{deal.title}}
- [ ] Note and deed of trust executed
- [ ] Title policy ordered, lender insured
- [ ] Hazard insurance verified with lender as loss payee
- [ ] Wire instructions verified by phone
- [ ] Funds sent through title
- [ ] Recording confirmed
- [ ] Payment schedule set
{{org.name}} | {{today}}$tpl$);
