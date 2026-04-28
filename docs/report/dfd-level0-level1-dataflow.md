# DFD Level 0, Level 1, and Data Flow (AIMARES)

## 3. DFD Level 0 (Context Diagram)

### System Boundary
The AIMARES system boundary includes all internal orchestration and processing modules (intake handling, DDA, RAG retrieval orchestration, multi-agent generation, validation/gap loop, composition, and artifact persistence).

### Confirmed External Actors
- User
- Admin
- LLM Provider
- RAG System
- Jira
- Stitch
- Storage

### Any Other External System?
Yes.
- Browser/UI Client (execution and monitoring interface)
- Database Service (metadata persistence for runs, checkpoints, traces, mappings)

Note: If your supervisor wants only business-visible actors, you can keep the original 7 and treat Browser/UI + Database as deployment/infrastructure context.

### Level 0 Context Diagram (Mermaid)
```mermaid
flowchart LR
    U[User] --> S[AIMARES System]
    A[Admin] --> S

    S --> LLM[LLM Provider]
    S --> RAG[RAG System]
    S --> J[Jira]
    S --> ST[Stitch]
    S --> STG[Storage]

    UI[Browser/UI Client] --> S
    S --> DB[Database Service]
```

---

## 4. DFD Level 1 (Internal Processes)

### Confirmed Internal Modules
- Intake Processing
- Domain Detection (DDA)
- Retrieval (RAG)
- Multi-Agent Processing
- Validation + Gap
- Composition
- Storage

### Should UI Generation Be a Separate Process?
Yes.

Reason: UI generation has a distinct input/output contract (screen prompts/specs -> mockup assets/URLs), separate execution behavior (asynchronous external call with polling), and separate failure modes from core requirement generation.

### Level 1 DFD (Mermaid)
```mermaid
flowchart LR
    I[1.0 Intake Processing] --> D[2.0 Domain Detection DDA]
    D --> R[3.0 Retrieval RAG]
    R --> M[4.0 Multi-Agent Processing]
    M --> V[5.0 Validation + Gap]
    V --> C[6.0 Composition]
    C --> S[7.0 Storage]

    M --> U[8.0 UI Generation]
    U --> S
```

---

## 5. Data Flow (Very Important)

### Core Flow You Requested
- Brief -> Context Pack
- Context Pack -> Stories
- Stories -> Validation
- Validation -> Gap
- Gap -> Final Output
- Final Output -> Bundle

### Expanded Data Objects Per Flow
1. Brief -> Context Pack
- Input: problem statement, domain hints, roles, constraints, goals
- Output: structured context pack (personas, journeys, assumptions, risks, grounding refs)

2. Context Pack -> Stories
- Input: context pack + retrieved evidence
- Output: user stories with acceptance criteria and priorities

3. Stories -> Validation
- Input: story set + generated support artifacts
- Output: quality scores, ambiguity checks, coverage checks, defects list

4. Validation -> Gap
- Input: failed rules / weak sections / missing coverage
- Output: gap patch plan and corrected content fragments

5. Gap -> Final Output
- Input: patched stories and corrected supporting artifacts
- Output: validated final requirement set

6. Final Output -> Bundle
- Input: final validated artifacts
- Output: downloadable bundle (MD/JSON/CSV/trace metadata and related files)

### Data Flow Diagram (Mermaid)
```mermaid
flowchart TD
    B[Brief] --> CP[Context Pack]
    CP --> ST[Stories]
    ST --> VL[Validation]
    VL --> GP[Gap]
    GP --> FO[Final Output]
    FO --> BD[Bundle]
```

---

## Final Confirmation Snapshot
- Level 0 actors confirmed: Yes
- Additional external systems possible: Yes (UI Client, Database Service)
- Level 1 modules confirmed: Yes
- UI Generation as separate process: Yes
- Data flow chain confirmed exactly as requested: Yes
