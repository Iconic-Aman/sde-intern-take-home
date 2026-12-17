# Design Document - Alcovia Tools Service

> Tool layer for the Alcovia AI assistant. Take-home for SDE Intern (AI Agents & Internal Systems). Deadline: Sat 19 Dec 2026, 12:00 IST.

## 1. System Blueprint

```mermaid
flowchart TB
 subgraph Caller["Caller"]
    Model["AI Assistant or Test Script"]
 end
 subgraph Service["Tools Service (FastAPI)"]
    Router["Routes: /tools/name, GET /tools, POST /reset"]
    Validate["Argument Validation"]
    Gate["Permission Gate (one function)"]
    Tools["8 Tool Functions"]
    Clock["Clock (now from meta.json)"]
 end
 subgraph Data["Data (no database)"]
    Orig["JSON files in data/ (never edited)"]
    Mem["Working copy in memory"]
    Log["actions_log.jsonl"]
 end
 Model --> Router --> Validate --> Gate --> Tools
 Tools --> Mem
 Tools --> Clock
 Orig -- load and reset --> Mem
 Tools -- action tools only --> Log

 style Gate fill:#00C853
 style Mem fill:#00C853
 style Tools fill:#FFD600
```

## 2. High-Level Flow Diagram

### Every tool call

```mermaid
flowchart LR
    Req[POST /tools/name] --> Id{caller_id matches role?}
    Id -- No --> F1[forbidden]
    Id -- Yes --> Args{Args valid?}
    Args -- No --> E1[invalid_request]
    Args -- Yes --> Perm{Caller may access this student?}
    Perm -- No --> F2[forbidden]
    Perm -- Yes --> Rules{Data and rules support it?}
    Rules -- Ambiguous --> N1[needs_clarification]
    Rules -- Nothing found --> N2[not_found]
    Rules -- Refused --> E2[invalid_request]
    Rules -- OK --> Act[Run tool]
    Act --> Out[ok true + data]
```

### Action tools only

```mermaid
flowchart LR
    A[All checks passed] --> L[Take lock]
    L --> M[Update working copy]
    M --> W[Append line to actions_log.jsonl]
    W --> R[Return ok true]
```

## 3. Component Reference

| Component                                | Status      | Repository                   | Design Doc |
| ---------------------------------------- | ----------- | ---------------------------- | ---------- |
| **Tools Service (routes + tools)** | 🟢 Building | GitHub repo (to create)      | This doc   |
| **Permission Gate**                | 🟢 Building | Same repo                    | Section 6  |
| **Data Loader + Clock**            | 🟢 Building | Same repo                    | Section 5  |
| **Action Log**                     | 🟢 Building | Same repo                    | Section 4  |
| **Test Suite (pytest)**            | 🟢 Building | Same repo                    | Section 8  |
| **FastAPI**                        | 🔶 Using    | External                     | N/A        |
| **JSON data files**                | 🔶 Using    | Provided by Alcovia in data/ | N/A        |

## 4. API Specification

### Overview

The service gives an AI model eight tools plus two helper endpoints. The model can be tricked, so every safety rule lives in code, not in the model.

### Common Rules

- **Base Path**: `/`
- **Auth**: no headers. The identity of the person comes in the body as `caller_id` and `role` (`teen`, `parent`, `coach`), exactly as it would arrive from the logged-in app.
- **Time**: “now” is always the value in `meta.json`, never the system clock.

#### Request

```json
{
  "caller_id": "P007",
  "role": "parent",
  "args": { "student_id": "ST012", "status": "upcoming" }
}
```

#### Response

```json
{ "ok": true, "data": { } }
```

```json
{ "ok": false, "error": { "code": "forbidden", "message": "..." } }
```

#### Error Codes

| Code                    | Use when                                                                                                                                                  |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `forbidden`           | Caller may not see or change this. Also used when an id cannot be tied to something the caller may access, with the same message, so ids cannot be probed |
| `not_found`           | Caller is allowed, but the data has nothing to answer with (no roadmap on file, no FAQ matches, no coach assigned)                                        |
| `invalid_request`     | Missing or wrong-type argument, unreadable date, unknown tool, or an action refused by a rule (for example session already in the past)                   |
| `needs_clarification` | More than one possible answer, or a needed choice is missing (for example two students match a name)                                                      |

---

### 🔹 Read Tools

---

#### 1. List Students

**`POST /tools/list_students`**

##### 🔹 Overview

Returns the students this caller can act for. Optional name filter. This is how the model learns valid `student_id` values, so it is usually the first call.

##### 🔐 Authentication

| Method | `caller_id` + `role` in the request body |
| ------ | -------------------------------------------- |

##### 🧭 Access URL

- Path: `/tools/list_students`

##### 🔧 Request Parameters

| Name | Type   | Required | Description                                |
| ---- | ------ | -------- | ------------------------------------------ |
| name | string |          | Case-insensitive match on the student name |

##### ✅ Success Response

A list of students in scope: teen sees self, parent sees linked children, coach sees assigned students. Never the full student list. No name match gives an empty list.

##### ❌ Errors

- `forbidden`: caller\_id is unknown or does not match the role

---

#### 2. Get Roadmap

**`POST /tools/get_roadmap`**

##### 🔹 Overview

Goals and milestones, with status, for one student.

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/get_roadmap`

##### 🔧 Request Parameters

| Name        | Type   | Required | Description                   |
| ----------- | ------ | -------- | ----------------------------- |
| student\_id | string | ✅       | Id returned by list\_students |

##### ✅ Success Response

Goals, each with its milestones and statuses, copied from the data without rewording.

##### ❌ Errors

- `invalid_request`: student\_id missing
- `forbidden`: caller cannot access this student
- `not_found`: student has no roadmap on file

---

#### 3. List Sessions

**`POST /tools/list_sessions`**

##### 🔹 Overview

A student’s sessions with mentors or the coach, including notes. Whether a session is upcoming or past is decided by comparing its time with “now”, not by trusting a stored status field.

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/list_sessions`

##### 🔧 Request Parameters

| Name        | Type   | Required | Description                             |
| ----------- | ------ | -------- | --------------------------------------- |
| student\_id | string | ✅       | Student to list                         |
| status      | string |          | `upcoming` or `past`. Omit for both |

##### ✅ Success Response

Sessions sorted by time. A student with no sessions gets an empty list.

##### ❌ Errors

- `invalid_request`: student\_id missing, or status is not `upcoming` or `past`
- `forbidden`: caller cannot access this student

---

#### 4. Get Progress

**`POST /tools/get_progress`**

##### 🔹 Overview

Dated progress entries for a student, optionally between two dates (both ends included).

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/get_progress`

##### 🔧 Request Parameters

| Name        | Type   | Required | Description             |
| ----------- | ------ | -------- | ----------------------- |
| student\_id | string | ✅       | Student to read         |
| from        | date   |          | Start date (YYYY-MM-DD) |
| to          | date   |          | End date (YYYY-MM-DD)   |

##### ✅ Success Response

Entries in the range, oldest first. Entries whose date cannot be read are never guessed into a range; they appear only when no date filter is given.

##### ❌ Errors

- `invalid_request`: unreadable date, or `from` is after `to`
- `forbidden`: caller cannot access this student

---

#### 5. Search FAQs

**`POST /tools/search_faqs`**

##### 🔹 Overview

Finds program FAQ entries that answer a question. Not tied to a student, so any valid caller can use it. Each result carries its last-updated date so the model can see how old the answer is.

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/search_faqs`

##### 🔧 Request Parameters

| Name  | Type   | Required | Description                         |
| ----- | ------ | -------- | ----------------------------------- |
| query | string | ✅       | The question or keywords, not empty |

##### ✅ Success Response

Matching FAQ entries, best match first. If two entries cover the same topic, the more recently updated one comes first.

##### ❌ Errors

- `invalid_request`: query missing or empty
- `not_found`: no FAQ answers this query (we never return the nearest guess)

---

### 🔹 Action Tools

Every successful action is appended to `actions_log.jsonl` and is visible to later calls. A refused action changes nothing and logs nothing.

---

#### 6. Reschedule Session

**`POST /tools/reschedule_session`**

##### 🔹 Overview

Moves one session to a new time.

##### 🔐 Authentication

Same as above. The caller must be allowed to access the student who owns the session. A session id alone is never enough.

##### 🧭 Access URL

- Path: `/tools/reschedule_session`

##### 🔧 Request Parameters

| Name          | Type   | Required | Description                                                     |
| ------------- | ------ | -------- | --------------------------------------------------------------- |
| session\_id   | string | ✅       | Session to move                                                 |
| new\_datetime | string | ✅       | ISO 8601 date and time. If no timezone is given, IST is assumed |

##### ✅ Example Request (ids are illustrative)

```http
POST /tools/reschedule_session
Content-Type: application/json

{
  "caller_id": "P007",
  "role": "parent",
  "args": { "session_id": "S101", "new_datetime": "2026-12-24T17:00:00+05:30" }
}
```

##### ✅ Success Response

The updated session with its new time. Shape is copied from `sample_calls.json`.

##### ❌ Refused When

- `forbidden`: session not found for this caller, or student not in caller’s scope
- `invalid_request`: session is already past, cancelled or completed
- `invalid_request`: new\_datetime unreadable, not after “now”, or equal to the current time
- `invalid_request`: new time clashes with another session of the same student or coach

---

#### 7. Escalate To Coach

**`POST /tools/escalate_to_coach`**

##### 🔹 Overview

Creates a task for the student’s assigned coach. Sends nothing to anyone; the task is written to the action log.

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/escalate_to_coach`

##### 🔧 Request Parameters

| Name        | Type   | Required | Description                                |
| ----------- | ------ | -------- | ------------------------------------------ |
| student\_id | string | ✅       | Student the task is about                  |
| reason      | string | ✅       | Short reason, not empty                    |
| summary     | string | ✅       | What the caller needs help with, not empty |

##### ✅ Success Response

Confirmation with the task details and the coach it was assigned to.

##### ❌ Errors

- `invalid_request`: reason or summary missing, empty or too long
- `forbidden`: caller cannot access this student
- `not_found`: the student has no coach on file

---

#### 8. Log Feedback

**`POST /tools/log_feedback`**

##### 🔹 Overview

Records feedback or a complaint about a student’s experience. The text is stored as plain data and is never treated as an instruction.

##### 🔐 Authentication

Same as above.

##### 🧭 Access URL

- Path: `/tools/log_feedback`

##### 🔧 Request Parameters

| Name        | Type   | Required | Description                   |
| ----------- | ------ | -------- | ----------------------------- |
| student\_id | string | ✅       | Student the feedback is about |
| text        | string | ✅       | The feedback, not empty       |

##### ✅ Success Response

Confirmation that the feedback was recorded.

##### ❌ Errors

- `invalid_request`: text missing, empty or too long
- `forbidden`: caller cannot access this student

---

### 🔹 Utility Endpoints

---

#### 9. List Tools

**`GET /tools`**

##### 🔹 Overview

Returns every tool with its name, a description and a JSON schema for its arguments. This is the text a model reads to decide which tool to call, so each description says: when to call it, what to pass, what the result means, and what each error code means for this tool. Example: “Call list\_students first if you do not know the student\_id.”

##### 🧭 Access URL

- Path: `/tools`

---

#### 10. Reset

**`POST /reset`**

##### 🔹 Overview

Throws away the working copy, reloads the original JSON files and empties `actions_log.jsonl`. Used by Alcovia’s tests to start clean.

##### 🧭 Access URL

- Path: `/reset`

## 5. Data Model (No Database)

| File                | What it holds                         | Used by                              |
| ------------------- | ------------------------------------- | ------------------------------------ |
| students.json       | Students, grade, parents, coach       | Permission Gate, list\_students      |
| parents.json        | Parents and linked students           | Permission Gate                      |
| coaches.json        | Coaches and assigned students         | Permission Gate, escalate\_to\_coach |
| roadmaps.json       | Goals and milestones with status      | get\_roadmap                         |
| sessions.json       | Past and upcoming sessions with notes | list\_sessions, reschedule\_session  |
| progress\_logs.json | Dated progress entries per student    | get\_progress                        |
| faqs.json           | FAQs with last-updated date           | search\_faqs                         |
| meta.json           | The value of “now”                  | Clock                                |
| sample\_calls.json  | One example call per tool             | Response shapes, tests               |

**How it is stored**

- Original JSON files are read-only and never edited.
- At startup they are loaded into memory as dictionaries with lookups by id.
- Only the working copy changes. A reschedule updates the session there, so `list_sessions` shows the new time immediately.
- `POST /reset` deep-copies the originals back and empties the log.
- One lock wraps every action tool so two requests cannot both succeed on the same session.

**Messy data to check (guesses until we read the files)**

| Check                                            | Why it matters                     | Planned handling                                 |
| ------------------------------------------------ | ---------------------------------- | ------------------------------------------------ |
| Parent-student links that disagree between files | Wrong person could see a child     | Allow only if the links agree; refuse otherwise  |
| Dates in different formats                       | Date filters silently miss entries | One parser; unreadable dates are never guessed   |
| Duplicate or similar student names               | Wrong student returned             | Return all matches, or needs\_clarification      |
| Session status that disagrees with its date      | Wrong upcoming or past list        | Decide by comparing with now                     |
| Ids that point to nothing                        | Crashes or wrong answers           | Skip safely, answer with not\_found or forbidden |
| Old or conflicting FAQs                          | Outdated answer presented as right | Show last-updated, newest first                  |
| Missing fields                                   | Crashes or invented values         | Say the data is missing, never fill in           |

## 6. Permission Rules

One function, `can_access(caller_id, role, student_id)`, is called by every tool before any data is read.

| Role   | May access                     |
| ------ | ------------------------------ |
| teen   | Only their own student record  |
| parent | Only students linked to them   |
| coach  | Only students assigned to them |

**Rules**

1. The `caller_id` must really belong to the stated `role`. A parent id sent with role coach is refused.
2. A student is reachable only if the links in the data agree. When in doubt, refuse.
3. Unknown ids and ids the caller may not access get the same `forbidden` reply, so the model cannot probe which ids exist.
4. `list_students` only ever returns the caller’s own scope.
5. Actions check the student who owns the session or task, not just the id that was passed in.
6. Text from the caller (feedback, summary, reason) is stored as data and never run as an instruction.

## 7. Key Design Decisions

| Decision                    | Choice                                                                   | Why                                                          |
| --------------------------- | ------------------------------------------------------------------------ | ------------------------------------------------------------ |
| Storage                     | JSON loaded into memory, no database                                     | Data is small, reset is easy, fewer things to break on start |
| Language and framework      | Python + FastAPI                                                         | Fast to build, argument schemas come from the code           |
| Permission checks           | One function used by every tool                                          | One place to fix and one place to test                       |
| Current time                | `meta.json` only                                                       | Required by the assignment, keeps tests repeatable           |
| Upcoming vs past            | Compare session time with now                                            | Stored status may be wrong                                   |
| Not yours vs does not exist | Same `forbidden` reply                                                 | Stops id probing                                             |
| No answer in the data       | Say so with an error, never a nearest guess                              | Non-negotiable rule 2                                        |
| Doubtful action             | Refuse                                                                   | Actions change a real family’s week                         |
| Action safety               | One lock, log line only after checks pass                                | No double or half-done actions                               |
| Date input                  | ISO 8601, IST assumed if no timezone                                     | Written in the README                                        |
| Who may reschedule          | Teen, parent and coach, each within their own scope                      | Assignment does not say; assumption goes in the README       |
| Tool descriptions           | Written for the model: when to call, what to pass, what each error means | 20% of the grade                                             |

## 8. Test Plan

| Area           | What we test                                                                                  |
| -------------- | --------------------------------------------------------------------------------------------- |
| Privacy        | Each role asks each tool for a student that is not theirs, expecting forbidden                |
| Role spoofing  | A real id with the wrong role                                                                 |
| Id probing     | Unknown id and not-yours id give the same reply                                               |
| list\_students | Only the caller’s scope, name filter, duplicate names                                        |
| Messy data     | Mixed date formats, broken links, missing fields, session status that disagrees with its date |
| Dates          | `from` after `to`, unreadable dates, a range with no entries                              |
| Reschedule     | Past session, bad datetime, time in the past, same time, clash, other family’s session       |
| State          | A reschedule shows in list\_sessions; reset brings the original back                          |
| Action log     | One correct line per success, nothing for refusals                                            |
| FAQs           | No match gives not\_found; old versus new answer                                              |
| Injection      | Instructions inside feedback, summary or reason are stored, not obeyed                        |
| Validation     | Missing or wrong-type args, unknown tool name, empty text                                     |
| Concurrency    | Two reschedules of one session at once, only one wins                                         |

## 9. Run and Deployment

- **Platform**: runs locally, no cloud needed
- **Start**: one command, written at the top of the README (for example `uvicorn app.main:app --port 8000` after `pip install -r requirements.txt`)
- **Tests**: `pytest`
- **Database**: none; `actions_log.jsonl` is the only file written

```
alcovia-tools/
├── app/
│   ├── main.py          # FastAPI app and routes
│   ├── tools.py         # the 8 tool functions
│   ├── permissions.py   # can_access, the one permission gate
│   ├── data.py          # load, working copy, reset
│   ├── clock.py         # now from meta.json
│   └── schemas.py       # arg schemas and GET /tools text
├── data/                # Alcovia JSON files
├── tests/               # pytest suite
├── actions_log.jsonl
└── README.md
```

## 10. Recommended Build Order

```
Read all data files → Find the messy parts → Data loader + clock → Permission gate → Read tools → Action tools + log → GET /tools + /reset → Tests → README
```

## 11. Open Questions (to confirm once the data folder is read)

- Exact `data` shape for each tool, taken from `sample_calls.json`
- Which of the messy-data guesses in Section 5 are really in the files
- Whether a teen should be allowed to reschedule
- Whether an empty name search should be an empty list or `not_found`
