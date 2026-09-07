# UK Residual Value Forecast — Business Guide

> **Who this is for:** Someone new to Ford Credit UK and residual value. No technical background needed.
>
> **How to read this:** Start at the top. First you will see **how Ford Options works**, then **when Ford loses and when Ford (or the customer) benefits**. After that come the names the team uses every day — **TCM, LPS, ALFA, PV, CV, CAP** — and finally **what the forecast actually calculates**.

---

## 1 — What kind of plan is this?

It is usually called **Ford Options** (similar to **PCP** — Personal Contract Purchase).

The customer does **not** pay the full car price up front. They pay:

1. A **deposit** (up front)
2. **Monthly payments** (often **36 months**, typically 2–4 years)
3. An **optional final payment** at the end — the **balloon** (in our data: `OFPBALLOON`)

That final number is **not extra profit for Ford**. It is the **agreed value of the car at the end of the deal** — what the customer would pay if they want to **keep** the car.

### Simple example: you buy a Ford Puma

Imagine a Ford Puma priced at **£30,000**. Numbers below are **illustrative**, not a live quote.

| Step | You pay | What it means |
|------|---------|----------------|
| Today — deposit | £3,000 | Money down when you sign |
| Every month for 36 months | ~£350 / month | Covers use of the car + interest |
| After 3 years — balloon (optional) | £12,000 | Only if you want to **own** the car |

**If you keep the car:** £3,000 + (36 × £350 = £12,600) + £12,000 balloon ≈ **£27,600** (plus any fees). You did not pay £30,000 on day one.

### After 3 years — the customer chooses

| Choice | What happens |
|--------|----------------|
| **1. Give the car back (handback)** | Stop paying. Do **not** pay the £12,000 balloon. Ford does **not** pay you £12,000 either. Walk away if mileage and condition are OK. |
| **2. Keep the car** | Pay the £12,000 balloon. The car is yours. |
| **3. Trade it in for a new Ford** | Dealer values the car. If it is worth **more** than £12,000 (e.g. £13,000), you have about **£1,000 equity** toward the next car. |

Think of the balloon as:

> “At the start of the deal, we agreed the car would be worth about this much after 3 years (within mileage limits).”

- If you **keep** it → you pay that amount.
- If you **return** it → you don’t pay it; Ford takes the car back.
- **Ford’s risk** → if the **real market value** is **less** than that agreed number, Ford can **lose money** when you hand it back.

That last point is **why Ford Credit runs this forecast**. It is **Ford’s residual value risk**, not money Ford pays the customer.

### Mileage

UK contracts are usually in **miles** (e.g. 36,000 miles over 3 years), not kilometres.

| Situation | What happens |
|-----------|----------------|
| Customer drove **within** the limit | Normal handback / keep / trade-in rules. **No extra mileage money** from the customer. |
| Customer drove **over** the limit | Customer usually **pays extra per mile**. That money helps Ford (reduces a loss or adds income). |

The “promise” is tied to **how much the car is used**. Ford does **not** pay the customer money back for staying within limits.

### Compared with buying the car outright

| Cash / hire purchase | Ford Options (this plan) |
|----------------------|---------------------------|
| Pay full price (or loan it all) | Deposit + smaller monthly amounts |
| Car is yours straight away (or after the loan) | Car is yours **only if** you pay the balloon |
| No “return the car” option | You can return it and **skip the balloon** |
| **You** take all resale risk | **Ford Credit** takes some resale risk (the guarantee) |

---

## 2 — When Ford loses, when Ford benefits, when the customer benefits

Your starting picture is right: **Ford is at risk if the customer returns the vehicle, stayed within mileage (so no extra charges), and the vehicle is now worth less than the balloon.**

The rest of the picture is: that is the **main loss case**, but not the only ending. Ford can also **benefit**, and the **customer** can benefit, depending on the choice and the market.

**Core idea:** Ford Credit sets a balloon (guaranteed future value) at the start. At the end the customer usually **hands back**, **pays the balloon and keeps**, or **refinances**. Residual value risk is about what happens when **real market value ≠ balloon**.

### When Ford Credit loses (or is exposed to loss)

**1. Handback with negative equity — the main risk case**

This is the case you described:

- Customer **returns** the vehicle
- Customer stayed **within mileage** (no extra mileage charges)
- Vehicle is in **acceptable condition** (no big damage charges)
- **Market value < balloon**

What happens: the customer walks away and does **not** pay the balloon. Ford takes the vehicle and must sell it. If the sale price **after auction/refurb costs** is below the balloon, **Ford absorbs the gap**. The customer is protected; Ford takes the hit. Ford effectively “over-guaranteed” the residual.

| Item | Amount (example) |
|------|------------------|
| Balloon (guaranteed) | £12,000 |
| Market value at maturity | £9,000 |
| Gap (loss area) | ~£3,000 |

**2. Many contracts underwater at once (portfolio)**

Even if each loss is small, Ford loses when many customers hand back, many vehicles are Amber or Red (negative equity), or depreciation is worse than expected (e.g. some EVs, weak used-car market). The **reserve** exists because of this: **expected handbacks × expected loss per vehicle**.

**3. The forecast was wrong (indirect)**

Ford may not lose on one contract immediately, but the book gets worse if CAP/market values fall faster than assumed, more customers hand back than expected, or a model depreciates sharply. That shows up as **higher reserves** and worse portfolio results over time.

### When Ford Credit benefits (or avoids loss)

**1. Customer pays the balloon and keeps the car — especially when the car is worth less**

Customer pays the full balloon in cash. Ford gets that money **without selling the vehicle**. If the car is actually worth less than the balloon, the customer keeps an “underwater” asset — but Ford already received the balloon.

| Item | Amount (example) |
|------|------------------|
| Balloon | £12,000 |
| True market value | £9,000 |
| Customer pays balloon and keeps car | Ford receives **£12,000** |

Ford avoids selling a £9,000 car and still collects £12,000. **Ford benefits.**

**2. Handback when the vehicle is worth more than the balloon (positive equity)**

Customer returns the vehicle. Market value **>** balloon. Ford sells and keeps the surplus (after costs and contract rules). This is a **good handback** for Ford — **Green** / in equity.

| Item | Amount (example) |
|------|------------------|
| Balloon | £12,000 |
| Sale value | £14,000 |
| Rough benefit to Ford | ~£2,000 |

**3. Customer exceeds mileage limits**

Over-limit customers pay **excess mileage**. That extra money **reduces Ford’s loss** on return (or adds income). Within limits = no extra payment. Over limits = customer pays more, which helps Ford.

**4. Customer settles early or does not hand back**

If the contract ends early (payoff, sale, etc.), Ford may **avoid a future handback at a bad time**.

**5. Customer refinances the balloon**

Ford (or a partner) may keep the relationship and earn interest, and does **not** have to take the vehicle back immediately — often better than a forced sale of a weak asset.

**6. Income along the way**

Across the life of the contract Ford also earns **interest** and **fees**. Even on a risky contract, Ford may have earned income **before** any end-of-contract loss.

### When the customer benefits

| Situation | Why the customer is better off |
|-----------|--------------------------------|
| **Hands back** a car worth **less** than the balloon, within mileage and condition | Walks away. Does **not** pay the balloon. Does **not** absorb the fall in used-car prices. **This is the protection Ford Options advertised.** |
| **Trades in / keeps** when the car is worth **more** than the balloon | Has **equity** toward the next car, or owns an asset worth more than the final payment. |
| **Stayed within mileage** | No extra mileage bill (whether they hand back or keep). |

The customer does **not** get a cheque from Ford for “the car being worth less.” The benefit of a cheap used-car market is: **they can hand it back and skip the balloon.**

### Comparison table (read this once)

| Situation | Customer action | Vehicle vs balloon | Mileage | Ford Credit | Customer |
|-----------|-----------------|--------------------|---------|-------------|----------|
| **Main loss for Ford** | Hands back | Value **below** balloon | Within limits | **Loses** (absorbs the gap) | **Benefits** (walks away; protected) |
| **Good handback for Ford** | Hands back | Value **above** balloon | Within limits | **Benefits** (sells for surplus) | Walked away; did not capture the extra value |
| **Customer keeps car** | Pays balloon | Value **below** balloon | Any | **Benefits** (gets full balloon cash) | Owns a car worth less than they just paid |
| **Customer keeps car** | Pays balloon | Value **above** balloon | Any | Neutral / OK (got the agreed balloon) | **Benefits** (equity in the car) |
| **Over-mileage return** | Hands back | Value **below** balloon | Over limit | Loss **reduced** (excess mileage paid) | Pays extra; protection is weaker |
| **Early settlement** | Ends early | Varies | Varies | Often **less risk** than a bad handback later | Depends on settlement terms |

**One sentence:** Ford loses mainly when the customer **hands the vehicle back**, the car is **worth less than the balloon**, and Ford **cannot recover the gap** (no excess mileage or damage charges). Ford benefits when the customer **pays the balloon** (especially on a low-value car), or **hands back a car worth more than the balloon**, or **pays extra charges** that offset the loss.

### How this links to the forecast in this project

The residual forecast does **not** predict each customer’s personal choice with certainty. For **every** live contract it estimates:

1. What the vehicle will likely be **worth at maturity** (CAP-based, after selling costs)
2. Whether that is **above or below the balloon** (P&L / equity)
3. A risk colour (**Green / Amber / Red**)

Finance then applies **handback rates** (not every underwater customer actually returns the car) to estimate **expected loss** for the **reserve**.

We do **not** re-forecast the customer’s monthly instalments. We care about: *if this vehicle comes back, what is it likely worth versus the balloon?*

---

## 3 — Names you will hear (keep this page)

Read this after the stories above. These words appear on files, in meetings, and in the rest of this guide.

> People sometimes say **“TCSM”** by mistake. The correct term here is **TCM**.  
> **ALFA is not the Alfa Romeo brand.** ALFA files still contain **Ford** vehicles (and other brands Ford Credit finances).

### The product and the risk

| Term | What it means |
|------|----------------|
| **Ford Credit Europe (FCE)** | Ford’s finance company in Europe. In the UK it lends on vehicles and runs Ford Options. |
| **Ford Options** | The customer plan in section 1 — deposit, monthly payments, optional balloon, handback option. |
| **TCM** | **Total Cost of Mobility** — internal name for the UK **Ford Options book**. All those live contracts together. |
| **Handback** | Customer returns the vehicle at the end instead of paying the balloon. Main source of residual value risk. |
| **Balloon / OFP (Option Final Payment)** | The **guaranteed** amount to own the car at the end — or skip paying if they hand back. Same idea as **guaranteed future value (GFV)**. |
| **Residual value (RV)** | What the vehicle is expected to be **worth at contract end** (usually from CAP). |
| **Residual value risk** | Risk that at handback the vehicle is worth **less** than the balloon Ford guaranteed. |
| **Equity / P&L** | Expected sale value (after costs) **minus** balloon. Positive = in equity (Green). Negative = Ford could lose if they hand back. |
| **Maturity** | Contract end date — when the customer must choose. |
| **Term** | Contract length in months (e.g. 36). |
| **Mileage allowance / annual miles** | Miles allowed without extra charge. Used to estimate value at maturity. |
| **Early settlement** | Customer ends the contract **before** maturity. |

### How the book is sliced (not brands)

The **same** forecast method is run **four times**. Two **segments** × two **vehicle types**.

| Term | What it means |
|------|----------------|
| **PV (Passenger Vehicle)** | **Cars** — Puma, Focus, Kuga, etc. |
| **CV (Commercial Vehicle)** | **Vans / commercial** — Transit, etc. PV and CV are **never** mixed in one final report. |
| **LPS** | One **internal portfolio segment** (a data feed / slice of the book). **Not** a car brand. |
| **ALFA** | The **other** internal segment. **Not** Alfa Romeo. Parallel slice of the same TCM book. |
| **Segment** | LPS **or** ALFA. Different source files; **same calculation**. |
| **Four runs** | **LPS PV**, **LPS CV**, **ALFA PV**, **ALFA CV** each cycle. Then LPS + ALFA are **combined** within PV, and within CV. |

```
                    PASSENGER (PV)          COMMERCIAL (CV)
                 ┌─────────────────┐    ┌─────────────────┐
    LPS segment  │  LPS + PV       │    │  LPS + CV       │
                 └─────────────────┘    └─────────────────┘
                 ┌─────────────────┐    ┌─────────────────┐
    ALFA segment │  ALFA + PV      │    │  ALFA + CV       │
                 └─────────────────┘    └─────────────────┘
                         │                       │
                         ▼                       ▼
              PV Analysed Accounts ALL    CV Analysed Accounts ALL
```

### Market prices and risk labels

| Term | What it means |
|------|----------------|
| **CAP / CAP HPI** | UK industry **used-vehicle valuation guide**. Not Ford’s opinion alone. |
| **CAP ID** | Code for a **specific model/spec**. Needed to look up the right price. |
| **Black Book** | CAP **current** used values (“what is it worth today?”). |
| **Gold Book (New / Used)** | CAP **future** depreciation curves. New vs used depends on plate/age. |
| **Plate / registration year** | UK plate era (e.g. “24 plate”). Affects which CAP curve applies. |
| **Clean vs Average** | CAP condition grades. **PV** usually uses **Clean**. **CV** usually uses **Average**. |
| **Forecast value** | What Ford would **actually get** if the vehicle were sold at maturity (CAP × auction performance − selling costs). |
| **Auction performance** | Share of CAP guide historically achieved at auction (e.g. ~96% cars, ~99% vans). |
| **Refurb / auction cost** | Flat selling cost per vehicle (e.g. **£221**). |
| **Status / RAG** | **G Green** = in equity; **A Amber** = small negative equity; **R Red** = large negative equity. |
| **Handback rate** | Share of customers in a bucket **expected to return** the vehicle (used in the reserve, not as a certainty per row). |
| **Reserve** | Money set aside for **expected residual losses**. Monthly forecast is an early view; **quarterly RV reserve** is the formal sign-off (Finance → CRO/CFO → ICAAP). |

### Files the business talks about

| Term | What it means |
|------|----------------|
| **Extract** | Spreadsheet of **every live contract** (account, model, dates, mileage, balloon, CAP ID). Separate **LPS extract** and **ALFA extract**. One ALFA extract can hold **cars and vans**; PV vs CV is split using the TCM file. |
| **TCM / MIS file** | Second report with richer contract detail. Joins to the extract on **account number**. File names often say *“TCM Information for Residual Risk Forecasting”*. **Car** vs **CV** in the name selects passenger vs commercial; **Car_ALFA / CV_ALFA** is the ALFA slice. |
| **MIS** | Management Information System — people say “TCM file” or “MIS file” for the same role. |
| **Forecast Parameters** | Business dials: auction %, selling cost, handback rates, model-name spelling fixes. |
| **Analysed Accounts** | **Main output** — one row per contract: forecast value, P&L vs balloon, status. |
| **Analysed Accounts ALL** | **LPS + ALFA** for the same vehicle type (one PV ALL, one CV ALL). |
| **Residual Report** | Older report. **Obsolete** — not what we build. |

---

## 4 — Why this process exists (and how often)

Ford Credit promised a balloon on tens of thousands of Ford Options contracts. Residual forecasting answers, for **every open contract**:

1. What will this vehicle likely be worth when the contract ends?
2. After realistic selling costs, what will we **actually** get?
3. Compared with the balloon, is it profit, small loss, or large loss?
4. How do we **classify and sum** that for Finance, Risk, and the reserve?

This is **not** a black-box AI guess. It is a **repeatable calculation**: CAP guides + Ford’s agreed parameters + each contract’s facts.

| Cadence | Purpose |
|---------|---------|
| **Monthly** | Early view for Marketing and risk — “what does the book look like now?” |
| **Quarterly** | Formal **residual value reserve** and ICAAP sign-off |

| Audience | What they need |
|----------|----------------|
| **Finance / Treasury** | Quarterly RV reserve, ICAAP, reporting |
| **Risk (CRO office)** | Negative equity, model concentrations, trend |
| **Marketing / Product** | Monthly handback risk and model performance |
| **Operations** | Data issues (missing CAP ID, odd mileage) before they hit the reserve |

---

## 5 — What this project is doing

Today the UK team runs this in **Alteryx** plus **Excel**. That is hard to maintain, manual, and hard to audit.

**Goal:** a **controlled, automated** forecast that uses the **same business inputs**, produces **Analysed Accounts** (then PV ALL and CV ALL), runs the **four slices** with one method, and is repeatable.

**Not rebuilding:**

- **GDMS Options Maturity Report** — obsolete
- **Residual Report.xlsx** — obsolete; deliverable is **Analysed Accounts**

**CAP ingestion** is a separate stream that **loads** industry prices. This forecast **consumes** those prices to value the TCM book.

---

## 6 — Inputs each run (business language)

**Static** files change rarely. **Monthly** files are new each cycle.

### Static

| Input | Role |
|-------|------|
| **Forecast Parameters** | Auction %, flat selling cost, Amber/Red handback rates, model-name lookup (so “ECO SPORT” and “ECOSPORT” are one model). |
| **LPS Header** | Consistent column names for the messy extract. |
| **CAP column layouts** | What each raw CAP column means (mileage bands, Clean/Average, forecast months). |

### Monthly — portfolio (per segment)

| Input | Role |
|-------|------|
| **Portfolio extract** | One row per live contract. Needs account, model, dates, term, mileage, **balloon**, **CAP ID**. |
| **TCM / MIS information file** | Enriches the extract and **selects the slice**: Car vs CV, LPS vs ALFA. Accounts must **match**. |

| Vehicle type | LPS TCM file | ALFA TCM file |
|--------------|--------------|---------------|
| Passenger (PV) | TCM … **Car** … (no ALFA in the name) | TCM … **Car_ALFA** … |
| Commercial (CV) | TCM … **CV** … | TCM … **CV_ALFA** … |

Only accounts in **both** the extract and the correct TCM file for that run are included.

### Monthly — market prices (CAP)

| Input | Role |
|-------|------|
| **Black Book** | Current values — especially contracts **close to maturity**. |
| **New Gold Book** | Future values for **new plates**, typically **12+ months** to maturity. |
| **Used Gold Book** | Future values for **older plates**. |

CAP files are **shared** across LPS and ALFA. Segments differ by **which contracts** you attach prices to, not by different CAP products.

### Data quality (what “good” looks like)

- Account numbers **match** extract ↔ TCM (ALFA numbers sometimes need cleaning, e.g. prefixes like `A…/1`).
- Valid **CAP ID** for ~95–96% of contracts; the rest need an agreed unvalued rule.
- Maturity and mileage realistic for the term.
- **Benchmark date** is usually the **last day of the previous month** (e.g. 31 May for a June run).

---

## 7 — What we calculate (steps, in order)

### Step 1 — One record per contract

Match extract to TCM on account number. Keep this run’s slice (LPS or ALFA, PV or CV). Fix model names. Apply exclusion rules.

### Step 2 — Timing and mileage

**Months to maturity** from the benchmark date (never negative). **Projected mileage at maturity** from allowed miles and time on contract. CAP prices depend on **age/plate and mileage**.

### Step 3 — CAP value at maturity

1. **Which book:** 12+ months and current plate → New Gold Book; 12+ months and older plate → Used Gold Book; under 12 months → blend Used Gold Book with Black Book (nearer maturity = more current value).
2. **Which grade:** PV → **Clean**; CV → **Average**.
3. **Mileage:** if projected miles sit **between** CAP bands, **blend** the two prices.

### Step 4 — What Ford would actually receive

```
Forecast value  =  CAP value at maturity
                   ×  auction performance
                   −  refurb / auction cost
```

Typical dials: auction ~**96.3%** PV / ~**99.3%** CV; cost **£221** per vehicle.

### Step 5 — P&L vs balloon

```
P&L  =  Forecast value  −  Balloon (OFP)
```

Positive = vehicle likely worth **more** than the guarantee. Negative = Ford could lose that gap **if** the customer hands back.

### Step 6 — Green / Amber / Red (illustrative)

| Status | Typical rule |
|--------|----------------|
| **G — Green** | P&L **≥ 0** |
| **A — Amber** | Small loss, e.g. £0 to −£1,000 |
| **R — Red** | Larger loss, e.g. below −£1,000 |

### Step 7 — Four files, then two deliverables

Each run writes **Analysed Accounts** (one row per contract). Then:

- **PV Analysed Accounts ALL** = LPS PV + ALFA PV
- **CV Analysed Accounts ALL** = LPS CV + ALFA CV

The **reserve** (return rates × volumes) is a **later Finance step**. It depends on these files being right.

---

## 8 — Same Puma: numbers the forecast would show

Puma, 36 months, **£12,000 balloon**. Deposit and monthly payments are **already paid**; we do not re-forecast them.

Suppose CAP at allowed mileage is **£9,000**. After auction performance and £221 costs, net might be **~£8,700**.

```
P&L  =  £8,700  −  £12,000  =  −£3,300     →  Red
```

| If the customer… | Ford Credit |
|------------------|-------------|
| **Keeps** the car (pays £12,000) | Gets the balloon; residual **loss does not crystallise** |
| **Hands it back** (within mileage) | Takes a ~£8,700 car against a £12,000 guarantee — about **£3,300** risk |
| **Trades in** above £12,000 | Customer has equity; this is **not** a residual loss for Ford |

Repeat for every open contract. Then Finance weights by **who is expected to hand back**.

---

## 9 — Common questions

**What kind of plan is this?**  
Ford Options (like PCP). Deposit + monthly + optional balloon. Customer can hand the car back and skip the balloon. See sections 1–2.

**Is Ford at risk if the customer returns the car, stayed within mileage, and the car is worth less than the balloon?**  
**Yes — that is the main loss case.** See section 2.

**When does Ford benefit?**  
Customer **pays the balloon** (especially if the car is worth less), or **hands back a car worth more than the balloon**, or pays **excess mileage / damage** that offsets a loss.

**When does the customer benefit?**  
Mainly by **handing back** when the car is worth **less** than the balloon (the guarantee works), or by having **equity** when the car is worth **more**.

**What is TCM?**  
Internal name for the UK Ford Options portfolio.

**What is LPS vs ALFA?**  
Two **internal data segments**, not brands. Same method; different files; then combined per vehicle type.

**What is PV vs CV?**  
Cars vs commercial. Separate reports. Different CAP grade (Clean vs Average).

**What is CAP?**  
UK industry valuation guide.

**Why extract + TCM file?**  
Extract = finance book. TCM/MIS = extra detail **and** which slice (PV/CV, LPS/ALFA). Joined on account number.

**What is the deliverable?**  
**Analysed Accounts**, then **PV ALL** and **CV ALL**. Not the old Residual Report.

**What is obsolete?**  
GDMS maturity report and Residual Report.

**How accurate?**  
~95–96% of contracts get a CAP value. Rule-based and auditable, not AI.

---

## 10 — If you need more detail

| Topic | Where |
|-------|--------|
| Architecture / pipeline steps | [residual-forecast-overview.md](./residual-forecast-overview.md) |
| Input file columns | `python/residual-forecast/input-files.md` |
| Dummy-vehicle walkthrough | `docs/residual-forecast/worked-example.md` |
| Quarterly reserve / sign-off | `python/residual-forecast/uk_rv_reserving.md` |

---

*UK TCM Residual Value Forecast — onboarding guide. Ford Options / TCM book; LPS & ALFA segments; PV & CV.*
