# Ethics Undertaking and Contribution Record

**Project:** Scalable Online-Exam Server — CS-321 Computer Networks, Assignment 3  
**University:** COMSATS University  
**Instructor:** Tahir Maqsood

## Ethical and safe-use undertaking

We confirm that security-related experiments for this project were limited to the instructor-approved, isolated Docker lab. We did not direct SYN, slow-client, or other attack-style traffic at public systems, university networks, production services, or targets for which we lacked authorization. The lab scripts check that the Docker network is internal before running network probes. We will stop an experiment if traffic could leave the lab or affect another system, preserve relevant run evidence, and report the setup and limitations accurately.

The instructor approved and signed the lab undertaking. The signed original is currently held by the instructor; this file records the undertaking and disclosure for the project submission.

## Tools and materials used

- **Python 3** for the protocol, threaded and asyncio servers, student client, load generator, experiment runners, metrics, and analysis scripts.
- **SQLite** for persistent exam sessions and answers, using WAL mode and configured durability settings.
- **Docker / Docker Compose** for the isolated server and client lab, internal networking, and campus, broadband, and mobile path profiles.
- **PowerShell / Windows terminal** for project commands and local development; **Linux container tools and kernel network counters** for lab-side network observations where available.
- **Git** for source tracking where used by the group.
- **OpenAI Codex** for assistance with parts of the code and written project text, including drafting, implementation suggestions, and debugging support.
- The course assignment brief and cited TCP references (RFC 9293, RFC 6298, and RFC 4987) informed the requirements and background.

No external project's source code was copied into this implementation. The separately supplied project was used as a reference for understanding expected coverage, and our implementation and written material were developed for this assignment.

## AI assistance and student responsibility

OpenAI Codex helped with parts of the code and text. The students reviewed the retained code and project text, tested the implementation and experiments described in the submission, and confirm that they can explain the system's operation, design choices, results, and limitations. The students remain responsible for checking correctness, attribution, and compliance with course policy. Any AI-assisted material retained in the submission is disclosed here.

## Group contribution record

The following areas reflect the proposed division of work used in the project documents. Before submitting, both students should confirm that this accurately records their actual contributions and amend it if needed.

| Member | Contribution area | Evidence in project |
|---|---|---|
| Muhammad Salman Sharif (SP25-BSE-157) | Protocol and session behavior, durable storage, correctness and recovery work; review and explanation of the overall system. | `protocol.py`, `store.py`, server/client code, recovery checks, and project documentation. |
| Syed Fawad Abbas (SP25-BSE-122) | Load-generation scenarios, isolated lab and transport measurements, result processing; review and explanation of the overall system. | `loadgen.py`, `run_experiment.py`, `experiment_matrix.py`, `labnet/`, `experiments/`, and experiment documents. |
| Both members | Reviewed and tested the submitted implementation and written work; discussed the design, experiments, findings, limitations, and can explain the project during evaluation. | Source tree, saved experiment evidence, `docs/FINAL_REPORT.md`, and related assignment documents. |

**Course / section:** CS-321 Computer Networks  

| Name | Registration number | Student signature | Date |
|---|---|---|---|
| Muhammad Salman Sharif | SP25-BSE-157 | ______________________________ | __________________ |
| Syed Fawad Abbas | SP25-BSE-122 | ______________________________ | __________________ |

**Instructor:** Tahir Maqsood  
**Instructor signature:** The signed lab undertaking is held by the instructor.
