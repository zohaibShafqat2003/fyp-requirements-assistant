# AIMARES: AI-Assisted Multi-Agent Requirements Engineering System

## Abstract

Software teams often begin with a short project idea, but actual development requires much more than a basic description. Before design and coding can start properly, the team needs clear functional requirements, non-functional requirements, user stories, traceability, and a shared understanding of domain-specific workflows. In practice, this early stage is often weak. Briefs are incomplete, roles are unclear, and important constraints are discovered late. This project addresses that problem through AIMARES, an AI-Assisted Multi-Agent Requirements Engineering System that converts a high-level project brief into a structured and traceable requirements bundle. The system uses a deterministic multi-agent pipeline instead of relying on a single large prompt. It combines a guided frontend intake, domain-driven analysis, retrieval-augmented grounding, multi-stage agent orchestration, validation, gap repair, and final artifact composition. The implementation uses a Next.js frontend, a FastAPI backend, Microsoft Agentic Framework integration, FAISS-based retrieval, structured Pydantic contracts, and persistent run tracking through database-backed checkpoints and artifact storage [1]-[3], [6]-[13].

The system is evaluated mainly through a hospital management benchmark that includes realistic workflows such as registration, appointments, emergency intake, admission, consultation, diagnostics, pharmacy, billing, insurance handling, and audit-related operations [4], [5]. The current implementation is able to generate role-aware user stories, SRS-style documentation, API specifications, UI/UX outputs, development planning artifacts, traceability files, quality reports, manifest metadata, and downloadable bundles [1]-[3], [11]. The project also supports crash recovery, replay without new model calls, step-wise debugging, and deterministic provenance through fixed workflow ordering, pinned retrieval state, canonical JSON handling, and manifest consistency checks [2], [3], [7], [11], [13]. Based on the available implementation and testing evidence, AIMARES demonstrates that AI can contribute meaningfully to requirements engineering when it is placed inside a controlled, explainable, and verifiable software process rather than used as a standalone text generator.

**Keywords:** requirements engineering, multi-agent systems, deterministic AI pipeline, retrieval-augmented generation, software requirements specification, traceability

## Chapter 1: Introduction

### 1.1 Motivation

Requirements engineering is one of the most important parts of software development, but it is also one of the easiest places for confusion to start. Many projects begin with a short brief such as “build a hospital management system” or “create an e-commerce application,” yet such statements do not explain the actors, workflows, risks, policies, interfaces, quality expectations, or implementation priorities needed by a development team. As a result, analysts and developers often spend a large amount of time expanding unclear ideas into usable requirements. If that expansion is done poorly, the project suffers from scope drift, rework, inconsistent stories, missing edge cases, and weak traceability.

In this project, I wanted to solve that problem by building a system that could take an initial brief and expand it into structured software requirements in a controlled way. The main challenge was that AI alone is not enough. A model can produce fluent text, but fluent text is not automatically good requirements engineering. It may still be vague, ungrounded, inconsistent, or too generic for real use. To solve this, I designed AIMARES as a multi-stage pipeline with separate responsibilities for domain preparation, retrieval, system analysis, business analysis, UI/UX planning, development planning, validation, gap handling, and composition [1], [2], [7]. This approach was chosen to improve grounding, make the workflow debuggable, and reduce the randomness that often affects AI-generated outputs.

Another strong motivation behind this project was the need for reproducibility. In a final year project or a professional engineering context, it is not enough to say that the system produced a document once. The result should be explainable, repeatable, and traceable. For that reason, AIMARES uses deterministic settings, pinned retrieval manifests, schema-safe outputs, checkpointing, replay support, and provenance metadata in the final bundle [2], [3], [7], [11]. These design choices make the system much closer to an engineering tool than a general-purpose chatbot.

### 1.2 Objectives

The main objective of this project was to design and implement a system that transforms a high-level software brief into a structured set of requirements artifacts. More specifically, the work aimed to create a guided input process for capturing richer briefs, detect domain context and role information in a deterministic way, ground later outputs through retrieval, generate requirements artifacts through a coordinated multi-agent workflow, and validate the quality of those outputs before final composition. A further objective was to ensure that the system remains traceable and recoverable by supporting manifest-based provenance, persistent checkpoints, replay mode, and crash recovery. Finally, the project aimed to test the system on a realistic benchmark, especially in the healthcare domain, while protecting against domain drift in other supported domains such as finance and e-commerce [1]-[5].

### 1.3 Main Contributions

The main contribution of this project is the design and implementation of a full-stack requirements engineering assistant that treats AI generation as a structured workflow rather than a one-step prompt. AIMARES contributes a deterministic multi-agent pipeline, a domain-driven preparation layer, a retrieval mechanism for contextual grounding, quality validation with gap repair, and a final composer that exports a broad set of software engineering artifacts [1]-[3], [7]-[11]. The project also contributes engineering features that are often missing in student AI systems, such as replay support, run checkpoints, artifact manifests, checksum verification, debug endpoints, and persistent thread history [2], [3], [7], [11], [13]. Another important contribution is the use of a hospital benchmark with explicit roles, capabilities, and constraints, which provides a realistic evaluation target for role-aware and workflow-aware requirement generation [4], [5].

### 1.4 Report Organization

This report is organized to follow the development of the system from problem definition to evaluation. Chapter 2 explains the background concepts that shaped the system, including AI-assisted requirements engineering, multi-agent orchestration, retrieval-based grounding, deterministic workflow design, and requirements quality validation. Chapter 3 presents the requirements of AIMARES itself, including functional, interface, database, and non-functional requirements. Chapter 4 discusses the design of the system by describing its layered architecture, workflow, data contracts, UI structure, and runtime behavior. Chapter 5 explains the implementation choices, technologies, and important modules in the actual codebase. Chapter 6 focuses on testing and evaluation, including benchmark usage, automated testing, replay and recovery checks, and current improvement areas. Chapter 7 concludes the report by summarizing the project’s contributions, reflecting on lessons learned, and identifying future work.

## Chapter 2: Background Study and Conceptual Basis

### 2.1 AI-Assisted Requirements Engineering

The core idea behind AIMARES is that AI can help software teams during the requirements engineering stage, especially when the available brief is still incomplete. In a normal workflow, analysts gather stakeholder needs, identify roles, derive functional requirements, refine constraints, and then convert these into documents and implementation-facing artifacts. This process is valuable, but it takes time and can become inconsistent when different people describe the same need in different ways. AIMARES addresses this by using AI to help expand and organize the initial brief, but only inside a controlled structure. The project does not treat the model as the single source of truth. Instead, it treats the model as one part of a larger engineering pipeline [1], [2].

This distinction is important. A one-shot AI response can easily sound impressive while still missing critical workflows or mixing personas incorrectly. In contrast, a pipeline can separate responsibilities. In AIMARES, one stage builds context, another generates stories, another plans UI and technical work, and another validates output quality. This separation reduces the chance that one weak step will silently contaminate the final result [2], [7], [9], [10].

### 2.2 Multi-Agent Orchestration

The project is based on the idea that different forms of analysis are better handled as separate tasks. For example, identifying domain goals is not the same as generating business stories, and neither of those is the same as validating output quality or preparing a downloadable bundle. The architecture therefore uses a multi-agent structure coordinated through a deterministic workflow. The current workflow contains eleven nodes: NodeA, NodeB, DDA_Prepare, RAG_Search, System_Analyze, Business_Analyze, UIUX_Design, LeadDev_Plan, Validate, Gap_Apply, and Compose [2], [6], [7].

This orchestration approach solves two practical problems. First, it gives the project a clean runtime sequence that is easier to test and reason about. Second, it allows each node to work with a well-defined input and output contract. In AIMARES, shared contracts such as `RunState`, `ContextPack`, `StorySet`, `UIUXPack`, `DevPlan`, `QualityReport`, and `ArtifactRef` help the system move information between steps without relying on loose text passing [2], [7], [11]. This makes the system more maintainable and also supports checkpoint hashing and replay.

### 2.3 Retrieval-Augmented Grounding

One of the major weaknesses of generic AI generation is domain drift. If a system is asked to write requirements for a hospital, it may still produce broad software phrases that ignore roles such as receptionist, lab technician, pharmacist, or billing officer. To reduce this problem, AIMARES includes a retrieval-augmented generation layer built on FAISS and embeddings. This layer searches domain-relevant material and injects evidence into later stages before they run [1], [2], [8].

The retrieval stage is not only about getting relevant text. It is also about preserving determinism. The system pins the active retrieval manifest hash and keeps that information in state and bundle metadata. This means that the same run can be understood in terms of a specific retrieval state rather than a changing background corpus [2], [8], [11]. In the current project direction, retrieval is especially important for strengthening the System Analyst output so that personas, journeys, goals, risks, and assumptions are grounded rather than generic [4].

### 2.4 Deterministic Workflow Design

Another key concept behind the project is determinism. In many AI systems, slightly different outputs appear even when the input seems unchanged. For creative tasks this may be acceptable, but for requirements engineering it creates problems. If the same brief produces inconsistent stories or different traceability each time, the system becomes difficult to trust. AIMARES therefore uses several controls to reduce this issue. These include low-temperature settings, fixed workflow order, canonical JSON handling, stable hashing, pinned versions for important components, persistent checkpoints, and replay mode that can rebuild outputs without new model calls [1]-[3], [7], [11], [13].

This deterministic mindset also influenced the implementation style. The workflow state is passed through structured models instead of being mutated freely, output shapes are preserved across native and framework-assisted paths, and final artifacts are packaged with manifest and checksum consistency rules [2], [7], [11]. These decisions may seem strict, but they make the system easier to verify and better suited for academic and engineering use.

### 2.5 Quality Validation and Gap Repair

Generating stories and specifications is only part of the problem. Those outputs also need to be evaluated. AIMARES therefore includes a validation stage that checks story quality using INVEST-style scoring, ambiguity checks, deduplication, and coverage auditing [1]-[3]. If the output does not meet expectations, the workflow can move into a gap application step, where missing or weak areas are repaired before validation is attempted again [2], [6], [7].

This loop matters because software requirements are useful only when they are both understandable and sufficiently complete. A set of stories can be grammatically clean and still fail to cover key journeys or important personas. In the active sprint context, the project specifically emphasizes improving the upstream System Analyst context pack because weak context leads to weaker downstream business analysis [4]. This confirms an important lesson from the project: better final documents come from better structured intermediate state, not only from better final prompts.

### 2.6 Current Project Focus

Although the project already includes the full end-to-end pipeline, the latest sprint documentation shows that current refinement work focuses on the System Analyst stage, especially for the hospital benchmark [4]. The main goal of this improvement cycle is to produce a stronger context pack with better goals, more domain-correct personas, more meaningful journeys, better risks and assumptions, and clearer RAG grounding. This shows that the project has moved beyond simple feature completion and is now focusing on quality improvement of the intermediate reasoning structure. That is a positive sign, because it means the system is being improved based on measurable output quality rather than appearance alone.

## Chapter 3: System Requirements

### 3.1 System Overview and Primary Use Cases

AIMARES is a requirements engineering assistant. Its main purpose is to accept a project brief and produce structured software requirements artifacts that can support analysis, design, and implementation. The primary external interaction begins when a user enters a brief through the frontend intake flow. The user can provide the project objective, select the domain, choose relevant roles, define capabilities, specify quality constraints, and submit the run for processing [1], [12]. After the run begins, the system processes the brief through the backend pipeline and eventually exposes downloadable outputs such as stories, SRS content, traceability files, and technical planning artifacts [1], [11], [13].

The main use cases of the system are therefore: capturing a structured project brief, automatically analyzing its domain, grounding the request through retrieval, generating requirement and planning artifacts, validating output quality, repairing detected gaps, and allowing users to inspect, replay, resume, or download results [1]-[3], [7], [11]-[13]. For development and debugging use, the system also supports viewing state snapshots, differences between checkpoints, and RAG evidence per node [4], [13].

### 3.2 Functional Requirements

The system must provide a guided and expert-mode interface for collecting project information and compiling it into a structured brief for backend processing [1], [12]. It must support domain-driven analysis that identifies the domain, journeys, ontology references, and role set associated with the brief [1]-[3]. It must perform retrieval over domain-specific indexed knowledge and inject those results into later AI-assisted nodes while preserving manifest information for reproducibility [2], [8].

The system must generate an intermediate context pack containing goals, personas, journeys, risks, assumptions, and retrieval references before story generation begins [4], [9]. It must then generate role-aware business stories with acceptance criteria, trace hints, and grounding references [2], [10]. It must also generate UI/UX output, technical development planning output, quality assessment output, and gap handling output before composing all final artifacts into a downloadable bundle [2], [7], [11].

In addition, the system must provide operational features beyond generation itself. These include checkpoint persistence, thread history, replay support, resume support after failure, signed artifact downloads, and debug access to state, diffs, and retrieval evidence [2], [3], [7], [11], [13]. These are functional requirements because the system is not only expected to generate content, but also to make the generation process observable and recoverable.

### 3.3 Interface Requirements

The user interface is implemented as a web-based frontend in Next.js. It must support a multi-step guided intake flow, expert-mode editing, draft persistence, progress indicators, and a final review stage before run submission [12]. The run view must support progress feedback and make the generated outputs accessible to the user. Since the backend operates through HTTP endpoints, the frontend must communicate with the API gateway using well-defined request and response envelopes [1], [2], [13].

On the backend side, the FastAPI gateway must provide routes for run creation, trace streaming, domain preparation, retrieval, validation, replay, resume, checkpoint inspection, thread inspection, and artifact download [1], [2], [13]. Storage interfaces must support retrieval of generated files, while internal system interfaces must pass validated structured objects between modules rather than relying on raw text exchange [2], [7], [11].

### 3.4 Database and Persistence Requirements

The project requires persistent storage for sessions, runs, trace events, artifacts, run checkpoints, and agent thread history [2], [3], [7], [13]. The system also stores stories, quality outputs, gap outputs, and other structured data in normalized or semi-structured form depending on the subsystem phase [3]. Checkpoint persistence is especially important because replay and resume both depend on previously stored workflow state [7], [13].

Generated artifacts must be stored with metadata such as type, filename, content type, size, and checksum. The system must also preserve provenance information such as workflow version, prompts version, rules version, and retrieval manifest hash in the final bundle metadata [2], [3], [11]. These persistence requirements make the system suitable for verification, auditing, and later comparison of runs.

### 3.5 Non-Functional Requirements

Determinism is one of the most important non-functional requirements in AIMARES. The same brief and same pinned configuration should produce the same workflow behavior and comparable artifacts. This is supported through low temperature, fixed workflow order, canonical state handling, pinned versions, and replay controls [1], [2], [7], [11]. Traceability is another major requirement. The system must explain what happened during a run by preserving events, evidence, checkpoints, and manifest data [2], [11], [13].

Security and privacy are also important, especially because the hospital benchmark deals with healthcare workflows and patient-related records. The architecture and benchmark material emphasize role-based access control, audit logging, and privacy-sensitive handling of data [2], [5]. Performance is handled as a design target. The architecture documentation states retrieval and end-to-end performance targets for local or normal operating conditions, especially around RAG response time and overall run latency for medium-sized outputs [2]. Reliability is addressed through crash recovery, resume functionality, artifact persistence, and best-effort storage handling [2], [3], [7], [11], [13]. Maintainability is supported through layered design, separate modules, typed contracts, and clear component boundaries [2], [3].

### 3.6 Project Feasibility

From a technical point of view, the project is feasible because it is implemented with a realistic and already integrated stack. The frontend, backend, retrieval subsystem, orchestration layer, validation modules, and composer are all present in the current codebase [1]-[3]. The project uses accessible engineering tools such as Python, FastAPI, Next.js, FAISS, PostgreSQL, Supabase, and Gemini integration rather than requiring unusual or unavailable infrastructure [1]-[3].

Operationally, the system is feasible because it addresses a real workflow gap. Student teams, analysts, and small development groups often need help moving from a rough brief to a more complete and reviewable set of requirements. AIMARES supports this need by providing structured outputs, progress visibility, and downloadable bundles [1], [12], [13]. From a legal and ethical angle, the project is also feasible because the system is designed around non-production benchmarking data, structured traceability, and privacy-conscious architecture rules. The documentation specifically notes that no PHI or PII is placed in the corpus, which reduces ethical risk in the current development setup [2].

### 3.7 Analysis of Core Workflow

The main system workflow begins with brief intake and ends with final bundle generation. After brief submission, the system creates the run state, identifies the domain, retrieves supporting evidence, builds a context pack, generates business stories, extends them into design and development artifacts, validates the outputs, optionally repairs gaps, and then composes the final deliverables [2], [6], [7], [11]. This sequence is the most important analysis model in the project because it defines how information flows from the user’s idea to the final artifact set.

The hospital benchmark demonstrates why this workflow matters. A hospital system has many connected sub-problems, including registration, appointments, emergency handling, diagnostics, pharmacy, billing, administration, privacy, and auditability [5]. A weak analysis process might focus only on registration and appointments, but AIMARES is designed to capture a broader set of interconnected journeys. This makes the workflow suitable for complex software problem spaces rather than only simple CRUD-style applications.

### 3.8 Conclusion

The requirements for AIMARES go beyond content generation. The system must capture better input, preserve context, generate multiple artifact types, validate quality, and remain deterministic and traceable throughout the process. These requirements shaped both the design and the implementation of the project.

## Chapter 4: System Design

### 4.1 Design Approach

The design of AIMARES follows a layered and modular approach. The architecture documentation describes the system from L0 to L6, covering the frontend, domain-driven analysis, retrieval, orchestration, quality validation, artifact composition, and storage/operations [2]. This design was chosen because the project combines user interaction, AI-assisted analysis, domain knowledge processing, validation logic, and persistent artifact management. A monolithic design would have made the system harder to extend and much harder to debug.

The project also separates deterministic orchestration from AI-assisted execution. The outer workflow runner remains fixed, while individual agent nodes can use framework-based chat agents internally [1], [2], [7]. This keeps the high-level process stable even when individual agent logic evolves. It also allows the system to keep checkpointing, diffing, and replay behavior under central control.

### 4.2 Design Constraints

Several constraints shaped the system design. The first major constraint was determinism. The workflow order, schema contracts, and hashing behavior all had to remain stable so that runs could be compared and reproduced [2], [3], [7], [11]. The second constraint was schema safety. Each major intermediate output needed to fit an expected structure because downstream components depend on it. This is especially true for the context pack, story set, quality report, and final artifact references [2], [7], [9]-[11].

Another constraint was the need to support both current and future domain expansion. The project currently gives special attention to hospital workflows, but it also keeps finance and e-commerce as regression-protected domains [4]. This meant that the system had to use reusable components such as catalogs, ontologies, glossary files, and retrieval policies rather than hard-coding one domain everywhere [2], [3], [8]. Finally, the system had to support recovery and debug visibility. This requirement strongly influenced the use of checkpoint persistence, thread storage, and debug endpoints [7], [13].

### 4.3 System Architecture

At a high level, the system consists of a Next.js frontend, a FastAPI gateway, a deterministic MAF workflow runner, an AF-based agent execution layer, a domain-driven analysis subsystem, a retrieval subsystem, a quality and governance subsystem, an artifact composer, and storage or operational services [1], [2]. The frontend is responsible for collecting structured project data and presenting progress and results. The FastAPI layer acts as the main entry point for API communication. The MAF runner controls the workflow sequence, while the AF layer executes agent logic inside specific nodes [2], [7].

Below the orchestration layer, the DDA subsystem handles domain identification and role preparation. The RAG subsystem provides evidence and glossary-aware grounding. After that, the agent nodes generate context, stories, UI/UX design outputs, development plans, and validation results. The composer then produces exported documents and bundles them with traceability and provenance information [1]-[3], [8], [11]. Persistent storage supports sessions, runs, checkpoints, traces, and downloadable artifacts [2], [3], [13].

### 4.4 Logical Design

The logical design revolves around a shared workflow state. The `RunState` model carries identity fields, brief data, prepared domain context, retrieved evidence, generated artifacts, routing state, warnings, and artifact references as the workflow moves forward [2], [7]. This state-centric design is useful because every node reads from and writes to a predictable structure. Instead of loosely chaining outputs, the system preserves a complete structured state that can be checkpointed and inspected at each stage.

Other important logical objects include the `DomainPack`, `AgentKit`, `ContextPack`, `StorySet`, `UIUXPack`, `DevPlan`, `QualityReport`, and `GapReport` structures [2], [3], [7], [9]-[11]. These objects define what each subsystem contributes to the final result. The logical model is therefore not only about data storage. It also defines how responsibility is separated across the pipeline.

### 4.5 Dynamic View

At runtime, the dynamic flow starts when the frontend submits a brief to the `/maf/hello` endpoint [1], [12], [13]. The backend creates a run and session, initializes workflow state, and launches the deterministic runner [7], [13]. The workflow then moves through setup, DDA preparation, retrieval, system analysis, business analysis, UI/UX design, lead development planning, validation, optional gap repair, and final composition [2], [6], [7].
