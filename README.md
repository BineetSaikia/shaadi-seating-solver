# Shaadi Seating Solver

**A web app that plans who sits where at a winter wedding, and re-plans in seconds when a family RSVPs late.**

Built for the **WeMakeDevs x AWS Winter Hacks** (Bharat Builds Tour). It runs on AWS: Amplify, API Gateway, Lambda and DynamoDB.

| | |
|---|---|
| **Live app** | https://shaadi-seating-p7hxmc.amplify.app |
| **Demo video (3 min)** | <paste your YouTube link here> |
| **Built by** | Bineet Saikia |

---

## Table of contents

1. [The problem, in plain words](#1-the-problem-in-plain-words)
2. [Who this is for](#2-who-this-is-for)
3. [The solution](#3-the-solution)
4. [See it in action](#4-see-it-in-action)
5. [Architecture](#5-architecture)
6. [The AWS services, explained for beginners](#6-the-aws-services-explained-for-beginners)
7. [How the solver works](#7-how-the-solver-works)
8. [API reference](#8-api-reference)
9. [Project structure](#9-project-structure)
10. [Run the solver on your own computer](#10-run-the-solver-on-your-own-computer)
11. [Deploy it yourself on AWS](#11-deploy-it-yourself-on-aws)
12. [Problems I hit and how I fixed them](#12-problems-i-hit-and-how-i-fixed-them)
13. [Honest limitations](#13-honest-limitations)
14. [What I would build next](#14-what-i-would-build-next)

---

## 1. The problem, in plain words

In India, a wedding can have 300 to 500 guests, and someone in the family has to decide who sits at which table. In winter this gets harder, because the seating has to respect real-life needs:

- **Grandparents** should sit at a **warm** table, away from the cold **draught** near the entrance or a tent flap.
- A guest in a **wheelchair** needs a table with **space and easy access**.
- Some relatives **cannot sit together** (for example, two uncles who are not speaking to each other).
- Every table has a **fixed number of seats**, and families want to sit together.

Most families do this on paper or in a spreadsheet. It takes hours, and then a family RSVPs at the last minute and the whole plan has to be redone. The hardest part is not making the first plan. **It is fixing the plan without moving everyone around** when something changes.

## 2. Who this is for

A family member or wedding planner who is organising the seating for a winter wedding and does not want to spend a night redoing the chart every time the guest list changes. No technical knowledge is needed to use the app.

## 3. The solution

You tell the app three things:

1. **Your tables:** how many seats each has, and whether it is warm, draughty, or wheelchair accessible.
2. **Your guest groups:** a family or a set of friends counts as one group (for example "Sharma family, 6 people"). Each group can need a warm table, need to avoid the draught, or need wheelchair access.
3. **Who must be kept apart:** pairs of groups that must never share a table.

Then you press **Solve seating**. The app returns a seating plan, drawn as round tables with coloured seats, and tells you in plain language if any rule could not be met.

When a family RSVPs late, you add them and press **Add late RSVP**. The app **re-plans starting from the current seating** and moves as few existing families as possible. It highlights the new family in green and anyone who had to move in gold.

### Main features

- Edit tables, groups and "keep apart" rules directly in the page.
- One click to load a sample wedding (10 groups, 44 guests, 5 tables).
- A visual plan: each table is a circle, each seat is a dot coloured by family.
- Plain-English warnings when a rule cannot be met (for example "Grandparents need a warm table but are at Table 5, which is not warm").
- Late RSVP handling that keeps the rest of the seating stable.
- Every plan is saved in a database so a late RSVP can be added to it later.

## 4. See it in action

The sample wedding is built so you can see both behaviours in under a minute.

1. Open the live app and click **Load sample wedding**, then **Solve seating**. You get a **Perfect plan** (every rule met): the grandparents and the wheelchair user are at the warm, accessible Table 1, and the two uncles are at different tables.
2. Scroll to **A family RSVPs late**. The default is the Gupta family: 6 people who need a warm table. Click **Add late RSVP**.
3. The app seats the Gupta family at a warm table and tells you it **moved only one family (Cousins)** to make room. Everyone else stays exactly where they were.

That second step is the heart of the project. A normal "start over" planner would reshuffle many families.

## 5. Architecture

### The big picture

```
 +---------------+    HTTPS     +----------------+    +------------+    +---------------+
 | Your browser  | -----------> |  API Gateway   | -> |   Lambda   | -> |   DynamoDB    |
 | (the website) | <----------- |  (HTTP API)    | <- |  (Python)  | <- | (saved plans) |
 +-------+-------+              +----------------+    +------------+    +---------------+
         |
         | page files are served by
         v
 +---------------+
 | AWS Amplify   |
 | (hosting)     |
 +---------------+
```

In words:

- **Amplify** hosts the website (one HTML file) and gives it a public web address.
- The website sends the wedding details to **API Gateway**, which is the front door to the backend.
- API Gateway hands the request to **Lambda**, which runs the Python solver.
- Lambda saves the finished plan in **DynamoDB** and sends the plan back to the browser.

### Flow 1: solving a new plan (`POST /solve`)

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as API Gateway
    participant L as Lambda (solver)
    participant D as DynamoDB
    B->>G: POST /solve (tables, groups, keep-apart rules)
    G->>L: invoke
    L->>L: run solver (greedy start, then improve)
    L->>D: save event and plan under a new eventId
    L-->>G: eventId, plan, score
    G-->>B: JSON response
    B->>B: draw round tables
```

### Flow 2: a late RSVP (`POST /late-rsvp`)

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as API Gateway
    participant L as Lambda (solver)
    participant D as DynamoDB
    B->>G: POST /late-rsvp (eventId, new group)
    G->>L: invoke
    L->>D: load saved event and current plan
    L->>L: re-solve starting from saved plan, penalising moves
    L->>D: save the updated plan
    L-->>G: plan, score, list of moved families
    G-->>B: JSON response
    B->>B: highlight new family (green) and moved families (gold)
```

### Why the browser also calls `OPTIONS`

Before a browser sends a request to a different website address, it first sends a small "is this allowed?" check called a **preflight** request (method `OPTIONS`). The Lambda answers it with CORS headers saying the website is allowed to call the API. Without this, the browser blocks the call and shows "Failed to fetch".

### The data stored in DynamoDB

One table, `SeatingEvents`:

| Field | Type | Meaning |
|---|---|---|
| `eventId` (partition key) | String | An 8-character id such as `0e113e47`, created on the first solve |
| `data` | String (JSON) | The tables, groups, keep-apart rules and the current plan, stored as one JSON string |

The whole event is saved as a JSON string because DynamoDB does not accept decimal numbers directly. A string avoids that problem and keeps the code simple.

## 6. The AWS services, explained for beginners

| Service | What it is | What it does in this project |
|---|---|---|
| **AWS Amplify** | Website hosting | Serves `index.html` at a public HTTPS address. Deployed by uploading a zip file. |
| **Amazon API Gateway (HTTP API)** | A managed front door for backends | Gives the backend public URLs: `POST /solve` and `POST /late-rsvp`, plus `OPTIONS` routes for the browser's preflight check. |
| **AWS Lambda** | Runs code without managing a server | Runs the Python solver only when a request arrives. Configured with 512 MB memory and a 30-second timeout. |
| **Amazon DynamoDB** | A managed NoSQL database | Stores each event and its current plan so a late RSVP can continue from where the plan was. On-demand capacity, so nothing is paid for idle time. |
| **IAM** | Permissions | The Lambda's role has permission to read and write the DynamoDB table. |

**Cost:** these services have a free tier, and an app this size stays within it. A billing budget alert is set as a safety net.

**Region:** everything runs in **ap-southeast-2 (Sydney)**. All services in one project must be in the same region.

## 7. How the solver works

### The idea in one paragraph

The solver gives every possible seating plan a **penalty score** (lower is better, 0 means perfect). It builds a reasonable first plan, then keeps trying small changes and keeps the ones that lower the penalty.

### Step 1: the penalty score

| What goes wrong | Penalty |
|---|---|
| A table has more people than seats | **1000 per extra person** |
| Two groups that must be kept apart share a table | **500** |
| A group that needs wheelchair access is at a non-accessible table | **200** |
| A group that needs warmth is at a table that is not warm | **50** |
| A group that avoids the draught is at a draughty table | **50** |
| (Late RSVP only) an existing family is moved to a different table | **5 per family** |

These numbers show what matters most. A table over capacity is nearly impossible, while a small comfort issue is a mild penalty. The solver always prefers breaking a small rule over a big one.

### Step 2: a first plan (greedy)

Groups are placed from largest to smallest. Each goes to the table with the most free seats. This is fast and usually decent, but it ignores the rules.

### Step 3: improve it (simulated annealing)

The solver repeats up to 30,000 times:

1. Make a small change: either move one group to another table, or swap two groups.
2. Recalculate the penalty.
3. **Keep the change if the penalty got lower.** Sometimes keep a worse change too, with a probability that shrinks over time. This stops the solver from getting stuck on a plan that is only slightly good.
4. Stop early if the penalty reaches 0.

It remembers the best plan seen and returns it.

Families are treated as **single units** and are never split across tables. A fixed random seed means the same input always gives the same plan, which makes the app predictable.

### Step 4: late RSVPs

The solver runs again with two differences:

- It **starts from the saved plan** instead of a fresh greedy plan.
- Moving an existing family costs 5 penalty points, and the search starts "cooler" (a low starting temperature), so it makes only small changes.

The result is a plan that fits the new family while leaving most families where they were. If there is a free spot, nobody moves. If not, it moves the fewest families it can find that keep the penalty low.

### Worked example from the sample wedding

- 5 tables of 10 seats, 10 groups, 44 guests.
- First solve: penalty **0**.
- A family of 6 who need a warm table arrives. The warm tables are nearly full, so someone has to move. The solver moves **only Cousins (5 people)** and seats the Gupta family at a warm table. Penalty: **5** (the single move).

## 8. API reference

Base URL: `https://2wz8gb84x6.execute-api.ap-southeast-2.amazonaws.com`

### `POST /solve`

Creates a seating plan and saves it.

Request body:

```json
{
  "tables": [
    {"id": "T1", "capacity": 8, "warm": true, "draughty": false, "accessible": true}
  ],
  "groups": [
    {"id": "Grandparents", "size": 3, "needs_warm": true, "avoid_draught": true},
    {"id": "WheelchairAunt", "size": 2, "needs_accessible": true}
  ],
  "conflicts": [["Uncle1", "Uncle2"]]
}
```

Response:

```json
{
  "eventId": "0e113e47",
  "plan": {"Grandparents": "T2", "WheelchairAunt": "T1"},
  "score": 0
}
```

### `POST /late-rsvp`

Adds one group to a saved event and re-plans.

Request body:

```json
{
  "eventId": "0e113e47",
  "group": {"id": "Gupta family", "size": 6, "needs_warm": true}
}
```

Response:

```json
{
  "plan": {"Gupta family": "T3"},
  "score": 5,
  "moved": ["Cousins"],
  "newGroupTable": "T3"
}
```

`moved` lists the families that changed tables. A `score` of 0 means a perfect plan.

### Field meanings

| Field | Where | Meaning |
|---|---|---|
| `capacity` | table | Number of seats |
| `warm` | table | Near a heater or sheltered |
| `draughty` | table | In a stream of cold air (near the door, a window or a tent flap) |
| `accessible` | table | Has room and a clear path for a wheelchair |
| `size` | group | Number of people |
| `needs_warm` | group | Must sit at a warm table |
| `avoid_draught` | group | Must stay away from draughty tables |
| `needs_accessible` | group | Needs wheelchair access |
| `conflicts` | request | Pairs of group ids that must not share a table |

## 9. Project structure

```
shaadi-seating-solver/
|-- backend/
|   |-- solver.py             # the seating algorithm (plain Python, no libraries)
|   `-- lambda_function.py    # AWS Lambda handler: routing, DynamoDB, CORS
|-- frontend/
|   `-- index.html            # the whole website (HTML, CSS and JavaScript in one file)
|-- test.py                   # runs the solver on your computer with sample data
`-- README.md
```

## 10. Run the solver on your own computer

You only need Python 3. No AWS account is needed.

```bash
# in the folder that contains solver.py and test.py
python test.py
```

`test.py` solves a small wedding, then adds a late family and prints the new plan, the penalty score, and the list of moved families.

## 11. Deploy it yourself on AWS

All steps use the AWS Console (no command line needed). Use one region for everything.

1. **DynamoDB:** create a table named `SeatingEvents` with partition key `eventId` (String), on-demand capacity.
2. **Lambda:** create a function `seating-solver` (Python 3.12 or newer). Add `solver.py` and `lambda_function.py`, then click **Deploy**.
   - Set **Timeout to 30 seconds** and **Memory to 512 MB** (the default 3-second timeout is too short).
   - Attach the `AmazonDynamoDBFullAccess` policy to the function's role (fine for a hackathon; use a narrower policy in production).
3. **API Gateway:** create an **HTTP API** with an integration to the Lambda and these routes: `POST /solve`, `POST /late-rsvp`, `OPTIONS /solve`, `OPTIONS /late-rsvp`. Keep the `$default` stage with auto-deploy on. Leave the gateway's own CORS setting empty, because the Lambda sets the CORS headers.
4. **Frontend:** in `frontend/index.html`, set the `API` constant to your API's Invoke URL.
5. **Amplify:** zip `index.html` (the file must be at the root of the zip) and use **Deploy with .zip** to publish it.

## 12. Problems I hit and how I fixed them

| Problem | Cause | Fix |
|---|---|---|
| Page showed **"Failed to fetch"** | The browser's CORS preflight got no `Access-Control-Allow-Origin` header | Added the CORS headers inside the Lambda, created `OPTIONS` routes, and cleared the gateway's own CORS so the two did not conflict |
| Lambda would time out | The default timeout is 3 seconds | Raised it to 30 seconds |
| A preview inside a chat app blocked the API | Sandboxed previews block outside network calls | Tested in a normal browser and on the Amplify URL |
| First sample wedding had no perfect plan | 44 guests in groups of awkward sizes cannot fill 6 tables of 8 | Redesigned the sample as 5 tables of 10 seats and checked it with the solver |
| Colours of two families looked alike | The colour spacing was too small | Spread the hues further apart |

## 13. Honest limitations

- The solver is a **heuristic**, not a mathematical proof of the best answer. It finds very good plans quickly, but in a hard case it could return a plan with a leftover penalty even when a perfect one exists. When it cannot reach 0, the page lists exactly which rules are broken.
- The late-RSVP step **discourages** moves with a small penalty, but it does not guarantee the absolute minimum number of moves.
- Families are never split across tables, and "keep apart" works on pairs of groups only.
- The sample has 44 guests. Larger weddings are not benchmarked yet.
- This is a hackathon build: the Lambda role has broad DynamoDB access, CORS allows any website, and there is no login, so anyone with an event id could update that event.

## 14. What I would build next

- **Import a guest list from a spreadsheet (CSV)** so a family does not type 400 names.
- **Natural-language rules** with Amazon Bedrock, for example "keep Uncle Raj away from Uncle Vikram" typed as a sentence.
- **Sign-in with Amazon Cognito** so each family only sees its own events.
- **Narrower permissions** and restricted CORS for production.
- **Table layout view** (position tables on a floor plan, mark the real draughty spots).
- **Print or export** the final seating chart as a PDF.

---

*Built by Bineet Saikia for the WeMakeDevs x AWS Winter Hacks.*
