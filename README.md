# Ratio 
> (Latin: reason, ground). From ratio decidendi — the determining ground of a judicial
> decision, what actually repeats and becomes a pattern.

See the portuguese(br) version of the documentation [here](Documentation/pt_br/README.md)

![home](Assets/home.jpeg)

## Contents
- [Introduction](#introduction)
- [Key Features](#key-features)
- [Product Backlog](#product-backlog)
  - [Sprint Distribution](#sprint-distribution)
  - [Estimate Scale](#estimation-scale)
  - [MoSCoW](#moscow)
  - [Out of scope](#out-of-scope)
- [Acceptance Criteria](Documentation/Scrum/acceptance-criteria.md)
- [DoD](Documentation/Scrum/definition-of-done.md)
- [DoR](Documentation/Scrum/definition-of-ready.md)
- [Task Model](Documentation/Scrum/task-model.md)
- [Product Goal](Documentation/Scrum/product-goal.md)
- [Functional Requirements](Documentation/Requirements/functional-requirements.md)
- [Non Functional Requirements](Documentation/Requirements/non-functional-requirements.md)
- [Architecture](Documentation/Architecture/README.md)
- [DevOps](Documentation/DevOps/README.md)
- [Ratio Manual](Documentation/pt_br/Manual/README.md) (Portuguese only)
- [Team](#team)
- [How to contribute](#how-to-contribute)
  - [Branches](#branches)
  - [Commits](#commits)
- [Dimensional Model](Documentation/Data/dimensional-model.svg)

## Introduction
Ratio sets out to eliminate the manual, fragmented work of case law analysis that keeps lawyers and judges from reliably identifying where the courts stand on a given thesis — letting them quickly assess its acceptance, recurrence and degree of consolidation to ground legal decisions and strategies. It does so by centralising and analysing case law, precedents and legal scholarship from TJSP, TJRJ, TJMG, STJ and STF in a legal Data Warehouse, with semantic search by topic and the generation of indicators and decision patterns traceable back to their original sources.
 
## Key Features
- **Topic search in natural language** — the user describes the case in their own words and gets the legal topic already identified, without having to build search syntax or know the technical name of the thesis.
- **Consolidated decision pattern** — acceptance rate, case volume and courts involved, computed automatically. Removes the manual tabulation of decisions in a spreadsheet.
- **Strength score for the understanding** — shows how settled (or how unstable) that pattern is, weighing agreement between decisions, volume, coverage and recency.
- **Traceability** — every number displayed leads back to its source and extraction date; no metric is invented or computed in the dark.
- **Multi-court coverage** — centralised data from TJSP, TJRJ and TJMG — the three state courts with the highest case volume in the country — plus the two superior courts, STJ and STF.
- **Access to related case law and scholarship** — to keep everything traceable, the data of every case behind a topic is shown inside the product, taken from the court's own site, and the rulings, the qualified precedents and the scholarship related to it stay reachable.

# Product Backlog

| ID | Priority | Sprint | Description | Estimate |
| --- | --- | --- | --- | --- |
| [**US-01**](Documentation/Scrum/acceptance-criteria.md#us-01--natural-language-topic-search) | Must | 1 | As a **user**, I want to type my case's topic in natural language and get curated legal topics — not a list of cases — so that I can find out how it is being decided without digging through one ruling at a time | 8 |
| [**US-02**](Documentation/Scrum/acceptance-criteria.md#us-02--results-ordered-by-strength-of-understanding) | Must | 1 | As a **user**, I want results ordered by how settled the understanding is, and not by text relevance, so that I find first what supports my thesis | 2 |
| [**US-09**](Documentation/Scrum/acceptance-criteria.md#us-09--read-the-understanding-in-prose) | Must | 1 | As a **user**, I want to read the topic's understanding in prose, opening with the number that answers the question and with the case count next to every percentage, so that I understand the pattern without opening a table | 8 |
| [**US-10**](Documentation/Scrum/acceptance-criteria.md#us-10--see-the-outcome-distribution-as-a-figure) | Must | 1 | As a **user**, I want to see the distribution of outcomes for the topic in a figure with the source stated, so that I can see at a glance how much is upheld, partially upheld and dismissed | 5 |
| [**US-21**](Documentation/Scrum/acceptance-criteria.md#us-21--know-what-to-cite-beyond-case-law) | Must | 1 | As a **user**, I want to see the legal scholarship related to the topic, with author, work and a link to the article when there is one, so that I know what to cite beyond case law | 8 |
| [**US-24**](Documentation/Scrum/acceptance-criteria.md#us-24--know-the-coverage-scope) | Must | 1 | As a **user**, I want every screen to make clear that the data covers TJSP, TJRJ, TJMG, STJ and STF, so that I do not draw a nationwide conclusion from a percentage that reflects only these five courts | 2 |
| [**US-25**](Documentation/Scrum/acceptance-criteria.md#us-25--know-the-source-and-date-of-every-number) | Must | 1 | As a **user**, I want to know the source and the extraction date of every number I am seeing, so that I know exactly what I am citing | 3 |
| [**US-26**](Documentation/Scrum/acceptance-criteria.md#us-26--see-no-data-explained-instead-of-an-empty-field) | Must | 1 | As a **user**, I want the screen to tell me what does not exist and why, instead of showing an empty field or a plausible value, so that I do not build a filing on data that does not exist | 3 |
| [**US-03**](Documentation/Scrum/acceptance-criteria.md#us-03--compare-theses-in-the-result-list) | Must | 2 | As a **user**, I want to see in each result the score, the area of law, the thesis title, a short summary, the courts, the volume, the period, the last decision and the favourable percentage, so that I can compare theses before opening any of them | 8 |
| [**US-04**](Documentation/Scrum/acceptance-criteria.md#us-04--filter-results-to-the-shape-of-my-case) | Must | 2 | As a **user**, I want to filter results by court, period, instance and minimum strength, seeing how many cases each court has, so that I can narrow the list down to my case | 5 |
| [**US-06**](Documentation/Scrum/acceptance-criteria.md#us-06--the-0-to-100-score) | Must | 2 | As a **user**, I want a 0-to-100 score telling me how settled the understanding on the topic is, so that I know whether the thesis is worth arguing or is an open fight | 8 |
| [**US-07**](Documentation/Scrum/acceptance-criteria.md#us-07--the-grade-in-legal-language) | Must | 2 | As a **user**, I want the score to come with a grade in language that already exists in the legal field — Consolidada, Dominante, Em formação, Divergente — so that I do not have to interpret an invented scale | 2 |
| [**US-11**](Documentation/Scrum/acceptance-criteria.md#us-11--see-the-alignment-evolve-over-time) | Must | 2 | As a **user**, I want to see how the topic's alignment evolved year by year, with the trend sentence, so that I know whether the understanding is settling or shifting | 5 |
| [**US-12**](Documentation/Scrum/acceptance-criteria.md#us-12--see-the-alignment-per-court) | Must | 2 | As a **user**, I want to see the topic's alignment by court, so that I know whether the thesis holds the same in São Paulo, Rio de Janeiro, Minas Gerais and the superior courts (STJ and STF) | 3 |
| [**US-14**](Documentation/Scrum/acceptance-criteria.md#us-14--compare-each-courts-behaviour) | Must | 2 | As a **user**, I want a table of each court's behaviour — decisions, alignment and date of the latest one — so that I can compare my court with the others | 3 |
| [**US-15**](Documentation/Scrum/acceptance-criteria.md#us-15--check-the-sample-of-cases-behind-the-topic) | Must | 2 | As a **user**, I want an auditable sample of the cases behind the topic, with panel, date and outcome, so that I can check the cases before citing them | 5 |
| [**US-17**](Documentation/Scrum/acceptance-criteria.md#us-17--know-whether-the-courts-panels-diverge) | Should | 2 | As a **user**, I want to know whether the panels of my court are deciding alike, so that I can spot internal divergence before deciding | 5 |
| [**US-27**](Documentation/Scrum/acceptance-criteria.md#us-27--export-the-topics-decisions) | Should | 3 | As a **user**, I want to export to CSV the decisions that support the topic, so that I can work the data outside the tool | 5 |
| [**US-28**](Documentation/Scrum/acceptance-criteria.md#us-28--copy-the-citation-ready-to-paste) | Should | 3 | As a **user**, I want to copy the topic's citation already with the source, the extraction date, the scope and the `n`, so that I can paste it without retyping | 3 |
| [**US-39**](Documentation/Scrum/acceptance-criteria.md#us-39--see-the-case-data-inside-ratio) | Should | 3 | As a **user**, I want to see the data of each case in the sample inside Ratio, taken from the court's own site, so that I can check the case without leaving the product | 5 |
| [**US-40**](Documentation/Scrum/acceptance-criteria.md#us-40--see-the-court-rulings-behind-the-topic) | Should | 3 | As a **user**, I want to see the rulings that make up the topic's case law, with court, judging body, date, summary and a link to the court's page, in the same table pattern as the cases, so that I can read how the courts decided and not only count the cases | 8 |
| [**US-41**](Documentation/Scrum/acceptance-criteria.md#us-41--see-the-qualified-precedents-related-to-the-topic) | Should | 3 | As a **user**, I want to see the qualified precedents related to the topic — súmulas, temas repetitivos, IRDR, IAC and repercussão geral — with type, number, court, thesis and status, so that I know what binds the courts on this topic and not only how they have decided | 8 |
| [**US-42**](Documentation/Scrum/acceptance-criteria.md#us-42--see-which-topics-have-shifted) | Should | 4 | As a **user**, I want to see which topics have shifted in the last two years, with the rate and the case count of each period, so that I know which understandings are turning before I rely on older decisions | 8 |
| [**US-43**](Documentation/Scrum/acceptance-criteria.md#us-43--see-the-topic-before-and-after-the-binding-thesis) | Should | 4 | As a **user**, I want to see on the topic's yearly chart the date the STJ judged the related repetitive theme, and how the topic's cases were decided before and after it, so that I know whether the courts changed course after the binding thesis | 8 |
| **US-13** | Could | 3 | As a **user**, I want the tab I am viewing to be reflected in the URL, so that I can send a colleague the exact link to the part I want to show | 5 |


## Sprint distribution

| Sprint | Window | Stories | Points |
| --- | --- | --- | --- |
| **Sprint 1** | 07/09 – 27/09 | 8 | 39 |
| **Sprint 2** | 05/10 – 25/10 | 9 | 44 |
| **Sprint 3** | 02/11 – 22/11 | 6 | 34 |
| **Sprint 4** (extra) | 23/11 – 11/12 | 2 | 16 |

Sprint 4 is an extra sprint, outside the planned delivery window. It brings two stories that improve the product for the Solutions Fair on 03/12 and run the DevOps added in the last sprints through the whole development process, and it closes on 11/12.

## MoSCoW

| Priority | Meaning |
| --- | --- |
| **Must** | Required for the delivery. Without it the product does not meet its main objective and is not assessable. Prioritised ahead of everything else. |
| **Should** | Important for a complete delivery. The product still works without it, but its absence is a real loss of quality, usability or coverage. Enters if there is capacity left after the Musts. |
| **Could** | Desirable improvement. Adds value but does not compromise the delivery if left out. First group to be cut when time or capacity gets tight. |
| **Won't** | Out of this delivery. Analysed and deliberately not built in this cycle — recorded in [Out of scope](#out-of-scope) so it does not come back as a surprise. |

## Estimation scale

| SP | Meaning | Layers | Uncertainty |
| --- | --- | --- | --- |
| **1** | isolated tweak: one text, one bit of formatting | 1 | none |
| **2** | the last piece of something another story already delivered | 1 | none |
| **3** | self-contained work in one layer: a block, a table, a component | 1 | none |
| **5** | two layers, or a rule someone has to define | 2 | some |
| **8** | goes from the database to the screen, or the team has never done it | 3+ | real |
| **13** | large **and** uncertain — top of the scale, a candidate for splitting in refinement | all | high |

## Out of scope

Analysed and deliberately not built in this cycle.

| Item | Why |
| --- | --- |
| **Criminal matter** | The product serves civil matter only. Criminal cases are not loaded, not searched and not answered by the chatbot. The meaning of an outcome inverts in criminal cases (a *procedência* is a conviction), and that would make a "favourable" percentage read the wrong way. |
| **Stale-data warning** (former US-29) | Removed from the backlog. The extraction date is already shown on every screen with numbers (US-25), so a separate warning with a staleness threshold adds nothing. |

## Team
<div align="center">
  <table>
    <thead>
      <tr>
        <th align="center">Integrante</th>
        <th align="center">Função</th>
        <th align="center">GitHub</th>
      </tr>
    </thead>
    <tbody>
          <tr>
        <td align="center">Vinicius de Pádua</td>
        <td align="center">Product Owner</td>
        <td align="center"><a href="https://github.com/orgs/vp-p"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">João Vitor Andrade</td>
        <td align="center">Scrum Master</td>
        <td align="center"><a href="https://github.com/joaoandrade17"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">João Vitor Baranov</td>
        <td align="center">Developer</td>
        <td align="center"><a href="https://github.com/JoaoBaranov"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">Victor Nogueira</td>
        <td align="center">Developer</td>
        <td align="center"><a href="https://github.com/victorgsnogueira"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">Richard Cordeiro</td>
        <td align="center">Developer</td>
        <td align="center"><a href="https://github.com/RichardCordeiro"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">Isaac Oliveira</td>
        <td align="center">Developer</td>
        <td align="center"><a href="https://github.com/IsaacOliveiraSouza"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
      <tr>
        <td align="center">Thiago Abreu</td>
        <td align="center">Developer</td>
        <td align="center"><a href="https://github.com/thiagosabreu"><img src="https://cdn.simpleicons.org/github/181717" alt="GitHub" width="22" /></a></td>
      </tr>
    </tbody>
  </table>
</div>

## How to contribute
### Branches
- **Feature branching + one branch per user story**
- **main:** the project's main, stable branch. It receives a merge every time a user story is completed, after review and approval.
- **usX** (e.g. `us1`, `us9`, `us21`): each user story has its own base branch, named after its number without leading zeros, where every task of that story is integrated.
- **us0:** the base branch of the **Technical Foundation** — the `0.Y` tasks (schema, pipeline, frontend skeleton) that belong to no user story.
- **task-id-task-name-with-dashes-instead-of-spaces:** every task gets its own branch, created from the branch of the user story it belongs to and merged back into it. The name is the task ID followed by its title on the board, with no reference to the user story — the ID already says which story it belongs to (`1.1` is from US-01, `0.12` from the Technical Foundation). No accents, backticks, quotes or slashes. Example: `0.12-Create-the-dw-schema-migration-and-apply-it-on-API-startup`
- **Protection:** nobody pushes straight to `main` or to a `usX` branch. Every change enters through a pull request from a task branch.
- **Documentation repository:** since the branches in this repository are not tied to tasks, they follow a different pattern. They carry the application name, the word "**DOCS**" and a description of what is being done — for example, `RATIO-DOCS-Definition-of-Done`, `RATIO-DOCS-Product-Backlog`
### Commits
**Every commit to any repository in this project must be written in English.**
Each commit should be small, descriptive and to the point, following the semantic convention:

- `feat:` description of the new feature
- `fix:` bug fix or unexpected behaviour
- `refactor:` code improvement with no change in behaviour
- `docs:` documentation update
- `test:` adding or changing the project's tests — unit, integration, contract, end to end
- `chore:` configuration, build or maintenance work

A commit carries **only the subject line**, with no descriptive body.

Example: `feat: add semantic search by legal topic`

### Releases
Every pull request to `main` carries **exactly one** `release:*` label. It decides the `vX.Y.Z` version published on merge. The release is created automatically once the CI on `main` passes.

| Label | When to use | Effect on the version | Example |
|---|---|---|---|
| `release:sprint` | the sprint's last pull request to `main` (the sprint delivery) | bumps **X** and resets Y and Z | `v1.2.1` → `v2.0.0` |
| `release:us` | a completed user story (`usX` → `main` pull request) | bumps **Y** and resets Z | `v1.2.1` → `v1.3.0` |
| `release:fix` | a fix that goes straight to `main` | bumps **Z** | `v1.2.1` → `v1.2.2` |
| `release:none` | a change with no effect for the client (CI, documentation) | publishes no release | — |

- **X** counts the delivered sprints, **Y** the user stories delivered since the last sprint and **Z** the fixes since the last user story.
- The sprint number goes up **at the end** of the sprint: `release:sprint` goes on the sprint's last pull request to `main`. If no user story pull request is left at the end, a delivery-only pull request is opened with that label.
- A task generates no version, because its pull request goes to `usX`, not to `main`. Neither does a fix inside a user story in progress: it goes into that `usX`.
- Before the first delivery, versions stay at `0.Y.Z`. The first delivered sprint produces `v1.0.0`.
- Each repository has its own numbering: the backend's `v1.2.0` does not match the frontend's `v1.2.0`.

Example of a sprint:

| Event | Label | Version |
|---|---|---|
| US-01 completed | `release:us` | `v0.1.0` |
| fix on `main` | `release:fix` | `v0.1.1` |
| US-02 completed | `release:us` | `v0.2.0` |
| sprint 1's last user story | `release:sprint` | `v1.0.0` |
| sprint 2's first user story | `release:us` | `v1.1.0` |