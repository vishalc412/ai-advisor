# Starting points: engineering work

Pick the closest one, say which you picked, and use it to ask better questions. It is a draft to change, never evidence: everything here is an `assumption` until the developer confirms it.

## Code review

- **Shape:** an agent with `read` access, so it judges without having written the code.
- **Ask for:** three past review comments that mattered, and one that was noise.
- **Settle:** what blocks a merge, what is only advice, and which files to skip.
- **Test with:** a change with one planted bug, and a clean change that should get no findings.

## Migration or upgrade

- **Shape:** a skill, because a person approves between steps.
- **Ask for:** the versions on both sides, one service already moved, and how to go back.
- **Settle:** the order, the point of no return, and what proves one unit is done.
- **Test with:** a small sample project that contains the hardest case.

## Test writing

- **Shape:** a skill. Add an instruction line for the test command if agents keep getting it wrong.
- **Ask for:** a test the team likes, and one they rejected.
- **Settle:** what to fake, what to run for real, and what not to test.
- **Test with:** code that has a bug. Good tests fail on it.

## Incident or log analysis

- **Shape:** an agent with `read` access and a connection to the logs, because it reads far more than it reports.
- **Ask for:** the last incident's timeline and its real cause.
- **Settle:** which systems it may read, how it shows doubt, and that it never changes production.
- **Test with:** saved logs from a solved incident, with names and customer data removed.

## Technical documents (ADR, design, API)

- **Shape:** a skill, with the team's own template in `assets/`.
- **Ask for:** the template, one document they are proud of, and who reads it.
- **Settle:** which sections come from code, which need a person, and what to write when a fact is unknown.
- **Test with:** a real past decision, compared with the document the team wrote.

## Release notes or changelog

- **Shape:** a script to collect the changes, called by a skill that words them.
- **Ask for:** the last two published notes.
- **Settle:** the audience, what to leave out, and who approves publishing.
- **Test with:** a past release, compared with what was published.

## Data or SQL work

- **Shape:** a skill. For live data, add a connection with a read-only account.
- **Ask for:** the table definitions, and three questions with known answers.
- **Settle:** the row limit, forbidden columns, and how to show the query used.
- **Test with:** the three known answers.
