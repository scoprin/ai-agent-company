# Brainstorm: Launch a new AI note-taking app

Date: 2026-12-09 00:00
Rounds: 3
Provider: mock
Agents: Ava, Milo, Lena, Kai, Nora, Sofia, Leo, Iris

> This is an example transcript. To generate a real one, run:
> `python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3`
> Transcripts are saved in `transcripts/`.

## Opening

**Ava (CEO):** Welcome to today's brainstorm on: Launch a new AI note-taking app. One question, one goal: leave this room with a decision and a next step. Everyone speaks once per round, and I will summarise at the end of each round.

## Round 1

**Lena (Product Manager):** Start with the user. The core user is someone who captures ideas all day — in meetings, on the go — and then cannot find them again. The must-have is effortless capture and instant search; everything else is a nice-to-have. I would validate this with 10 user interviews before we write a line of code.

**Kai (Software Engineer):** I would keep the architecture simple: a clean Python core, a small API, and a database that can grow from SQLite to Postgres later. The riskiest part is search quality, so I would prototype that first. I will add tests for the core flows from day one.

**Nora (Finance Officer):** The numbers first. A small launch should cost little: mostly engineering time, plus hosting and a modest marketing test. I would set a hard budget cap for the first 3 months and a break-even target: we need enough paying users to cover hosting and support before we scale spend.

**Leo (Marketing Manager):** The pitch has to be sharp. One audience, one sentence: the tool that turns scattered notes into answers in seconds. I would launch with a short demo video, a landing page and posts where note-takers already are. The first goal is 1,000 waitlist sign-ups.

**Iris (Data Analyst):** Measure what matters: how many people sign up, how many capture their first note, and how many come back in week 2. Without a baseline, every claim is a guess. I would set up those three metrics before launch and report them weekly.

**Sofia (HR Manager):** The people side matters as much as the plan. The workload needs to be realistic: Kai cannot build, test and launch alone in the same week. I would agree clear owners, protect focus time, and check in on energy levels every week so nobody burns out.

**Milo (Project Manager):** Here is a workable plan. Phase 1 (weeks 1–2): scope and design, owned by Lena and Kai. Phase 2 (weeks 3–6): build the core, owned by Kai. Phase 3 (week 7): test and launch, owned by me. My main risk is scope creep, so I will keep a written list of what is out of scope.

**Ava (CEO):** The discussion is converging. I am choosing focus over breadth — one strong use case first, the rest later. Lena owns the user problem, Kai owns the build, and Nora owns the numbers. If any of those three flags a risk, we pause and I decide.

## Round 2

**Lena (Product Manager):** I want to cut one feature the team loves but users do not need yet. The roadmap should be: v1 capture + search, v2 organisation, v3 sharing. Success means a new user reaches their first "aha" moment in under 2 minutes.

**Kai (Software Engineer):** Technically, this is feasible with proven tools — no new framework needed. My priorities are: a solid data model, fast search, and a deployment pipeline that lets us ship daily. I will flag any dependency that could become a single point of failure.

**Nora (Finance Officer):** I am watching unit economics. If the cost to serve one user is higher than what that user pays, growth makes the problem worse, not better. I want a price, a margin and a break-even point on one page before we commit more budget.

**Leo (Marketing Manager):** I would double down on the channel that brings the cheapest sign-ups and stop the rest. The message should be about the outcome — finding anything you wrote, instantly — not about the features. I will test two headlines and keep the winner.

**Iris (Data Analyst):** I want an experiment, not an opinion. Test two onboarding flows with real users and keep the one with higher activation. I will also name what we do not know yet — for example, whether users will pay — and how we will find out.

**Sofia (HR Manager):** I want to make sure the team has the skills it needs and a fair split of work. If we are missing a skill, we should name it now and plan for it — hire, learn or simplify — instead of discovering it mid-project.

**Milo (Project Manager):** The plan is on track if we protect the dates. My dependency watchlist is: Lena's user stories before Kai starts building, and Nora's budget sign-off before any paid tool is bought. I will flag any slip the day it appears, not at the end.

**Ava (CEO):** Round 2 confirms the direction. The open questions are price and the exact launch date. Lena and Nora will settle pricing this week, Milo will lock the date, and we will not add features without removing one first.

## Round 3

**Lena (Product Manager):** The product principle is simple: the user should feel smarter, not busier. I will write three user stories with clear acceptance criteria, and I will not approve the launch until 5 out of 5 test users complete the core task without help.

**Kai (Software Engineer):** The build order is: data model and storage, then capture, then search, then sync. I would use Python with a well-tested stack, keep the code modular so agents can own separate modules, and review every change before it merges.

**Nora (Finance Officer):** My recommendation is a free tier to learn, and a paid tier that starts only when the core value is proven. I will track burn weekly, and if spend passes the cap I set, we stop and re-plan instead of spending quietly.

**Leo (Marketing Manager):** The launch plan is: a teaser week, a launch day with a live demo, and a week of user stories. I would measure sign-ups, activation and cost per sign-up daily, and put more budget only behind the channel that is already working.

**Iris (Data Analyst):** Success is defined in advance: activation above 40%, week-2 retention above 25%, and a clear signal that users would recommend it. If the numbers miss, we change the product, not the definition of success.

**Sofia (HR Manager):** I would onboard the team with one shared goal, clear roles and a weekly check-in. Culture note: disagree openly, decide once, and then support the decision. That is how a small team stays fast without burning out.

**Milo (Project Manager):** I would run it as a 6-week project with a demo every Friday. Owners: Lena (product), Kai (build), Leo (launch), Nora (budget), Sofia (team load). If a milestone slips by more than 3 days, we cut scope — never the launch date.

**Ava (CEO):** Final call: proceed, in scope, with a small launch first. The team has a plan, a budget guardrail and a way to measure success. My decision is to ship the smallest version that proves the idea, learn from real users, and only then invest more.
