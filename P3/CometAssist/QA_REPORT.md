## Quality Assurance and Testing

### Testing Strategy

The testing strategy for CometAssist was developed based on the functional and quality requirements established in P2. Automated testing was conducted using pytest, Flask's test client, and isolated SQLite databases.

The test suite incorporates functional testing, unit testing, integration testing, boundary value analysis, negative testing, access-control testing, persistence testing, and performance testing. Manual usability inspection was conducted using browser developer tools.

Each automated test defines an expected outcome and compares it against the application's actual behavior using assertions. Temporary databases provide test isolation and prevent interference with application data.

### Test Suite

A total of 47 additional automated test cases were developed across eight testing files. Following integration with the other team members' implementation and tests, the complete project test suite contained 167 automated test cases.

| Test file | Tests | Requirements |
|---|---:|---|
| test_access_additional.py | 5 | QR-04 |
| test_database_integrity.py | 5 | FR-01, FR-05, FR-08 |
| test_escalation.py | 12 | FR-06 |
| test_ticket_submission.py | 8 | FR-01, FR-02 |
| test_ticket_visibility.py | 6 | FR-03, FR-04, QR-04 |
| test_configuration.py | 7 | FR-07, FR-08 |
| test_persistence.py | 1 | QR-02 |
| test_performance.py | 3 | QR-01 |
| **Total** | **47** | |

The combined team test suite also covers ticket status transitions, scheduler execution, individual ticket authorization, CSRF protection, and database failure handling.

### Representative Test Cases

| ID | Requirement | Test scenario | Expected outcome |
|---|---|---|---|
| TC-01 | FR-01 | Submit a ticket with valid information | Ticket stored with a unique ID, Open status and Normal priority |
| TC-02 | FR-01 | Submit a ticket without a title | Submission rejected and no ticket created |
| TC-03 | FR-02 | Submit a network-related ticket | Assigned to Network Services |
| TC-04 | FR-03 | Student views submitted tickets | Only their own tickets are displayed |
| TC-05 | FR-04 | Staff views team queue | Only active tickets assigned to their team appear |
| TC-06 | FR-04 | Queue contains different priorities | High-priority tickets appear first |
| TC-07 | FR-05 | Staff attempts valid and invalid status transitions | Only permitted transitions succeed |
| TC-08 | FR-06 | Eligible ticket reaches the 24-hour threshold | Ticket escalated to Tier 2 with High priority |
| TC-09 | FR-06 | Previously escalated ticket is checked again | No repeated escalation |
| TC-10 | FR-07 | Administrator changes category routing | Updated team assignment is stored |
| TC-11 | FR-08 | Administrator enters an invalid time limit | Invalid configuration rejected |
| TC-12 | QR-01 | Execute 25 mixed operations covering submission, student ticket lists and staff queues | Each operation completes within 10 seconds |
| TC-13 | QR-02 | Recreate application instance after saving 25 tickets | Tickets and settings remain unchanged |
| TC-14 | QR-03 | Inspect ticket form at 360 px and 1280 px | All three fields and Submit button are visible without horizontal scrolling |
| TC-15 | QR-04 | Unauthorized users attempt to access or modify protected resources | Access denied without exposing protected data or saving unauthorized changes |

### Quality Requirement Verification

**Performance (QR-01)**

Python's perf_counter function was used to measure request execution times. Three performance tests were conducted, including a mixed workload designed to cover the operations specified in QR-01.

The mixed workload consisted of 10 ticket submissions, eight student ticket list requests, and seven staff queue requests.

| Performance test | Measured time | Result |
|---|---:|---|
| 25 home page requests | 0.0426 seconds | Pass |
| 25 successful ticket submissions | 0.0652 seconds | Pass |
| 25 mixed operations | 0.0527 seconds | Pass |
| Slowest individual mixed operation | 0.0099 seconds | Pass |

All measured operations completed within the specified 10-second threshold. Database assertions confirmed that submitted tickets were successfully stored, and response-content assertions confirmed that the student ticket list and staff queue displayed the expected information.

These measurements were recorded during the dedicated performance test execution on December 11, 2026.

**Persistence (QR-02)**

Twenty-five tickets and modified configuration settings were stored before creating a new application instance using the same SQLite database. The retrieved records matched their original values, confirming data preservation across application instances. The combined test suite additionally verified that tickets with different statuses remained accessible after application-instance recreation.

**Usability (QR-03)**

Manual usability inspection evaluated readability, horizontal overflow, form alignment, button visibility, and responsive layout. The required ticket-form verification widths are 360 px and 1280 px. Responsive verification is assessed separately from automated pytest results.

**Security (QR-04)**

Positive and negative access-control scenarios verified role-based restrictions for students, staff members, administrators, and unauthenticated users.

The integrated test suite verified the following security scenarios:

- Unauthenticated access to protected ticket pages.
- Students attempting to view another student's ticket.
- Students attempting to modify administrator settings.
- Staff attempting to access or modify tickets assigned to another team.
- Missing or invalid CSRF tokens in form submissions.

Unauthorized requests were rejected, and applicable database assertions confirmed that protected records were not modified.

### Integration and Regression Testing

Testing was conducted iteratively throughout development. Initial testing against the application skeleton identified incomplete functionality. Seven validation-related passes during this stage were considered provisional because the corresponding application features had not yet been implemented.

After integrating the Ticket-Creation branch, nine tests failed because the updated application required session-bound CSRF tokens for form submissions.

The ticket submission, configuration, and performance tests were updated to retrieve and include valid CSRF tokens. Validation tests were also strengthened to verify specific HTTP responses and error messages, ensuring that invalid input was rejected for the intended reason.

Following successful regression testing, an additional mixed-workload performance test was developed to cover the three operation types specified in QR-01.

No application source code was modified as part of these testing corrections.

| Testing stage | Total | Passed | Failed |
|---|---:|---:|---:|
| Initial application baseline | 55 | 28 | 27 |
| Integrated implementation | 166 | 157 | 9 |
| CSRF compatibility corrections | 166 | 166 | 0 |
| Final regression testing with mixed workload | 167 | 167 | 0 |

### Final Test Execution Results

Test date: December 11, 2026

Application version: P3 v2.1 integrated implementation

Tested code commit: e0a8baf

| Testing category | Passed | Failed |
|---|---:|---:|
| Additional access control | 5 | 0 |
| Database integrity | 5 | 0 |
| Escalation | 12 | 0 |
| Ticket submission | 8 | 0 |
| Ticket visibility | 6 | 0 |
| Configuration | 7 | 0 |
| Persistence | 1 | 0 |
| Performance | 3 | 0 |
| **Additional QA tests** | **47** | **0** |
| Existing and other team tests | 120 | 0 |
| **Complete test suite** | **167** | **0** |

- Automated test pass rate: 100%
- Total execution time: 7.41 seconds
- Failed automated tests: 0

### Testing Limitations

Performance measurements were collected using sequential, in-process Flask test-client requests rather than production or concurrent browser workloads. These measurements exclude browser rendering and network latency.

Persistence testing verified application-instance recreation using the same database file rather than a full operating-system or server-process restart.

Responsive usability requires manual verification and is not represented in the automated test pass rate.

A 100% automated test pass rate confirms that all executed test scenarios passed but does not establish the absence of undiscovered defects.

### Test Reproducibility

Testing environment:

- GitHub Codespaces – Linux
- Python 3.14.2
- pytest 8.3.3
- Flask 3.1.3
- SQLite

Execute the complete test suite:

```
python -m pytest -v -s --tb=short
```

Execute the performance tests separately:

```
python -m pytest tests/test_performance.py -v -s --tb=short
```

Generate test execution evidence:

```
set -o pipefail
python -m pytest -q -s --tb=short | tee test_results.txt
```

Testing branch:

https://github.com/michmara13/CometAssist/tree/p3-testing-huzaifa

| Testing milestone | Commit |
|---|---|
| Initial automated testing suite | f2c876c |
| Integration and CSRF compatibility corrections | 1ac227e |
| Mixed-workload performance verification | e0a8baf |

### Conclusion

Final regression testing confirmed that all 167 automated test cases passed against the integrated implementation, including all 47 additional QA tests. Performance testing confirmed that the measured server-side operations completed within the required threshold.

The testing process provided evidence of functional correctness for the tested scenarios, identified integration-related compatibility issues, and established a reusable regression testing suite for evaluating future application changes.
