# Fresh independently reviewed evaluation — intake gate

This directory is the clean room for the **next** final evaluation. Nothing in
`eval/final_heldout/` qualifies: Amber's output from that package informed code
changes, so it is regression evidence only.

## Required package

Before Amber is run, place or identify all of the following in a separate
reviewer-controlled folder:

1. a complete public procurement specification;
2. a project-specific supplier offer or approved submittal that identifies the
   exact model and selected configuration (a family catalogue alone is not
   sufficient);
3. at least two competing bids, including one bid whose base price is absent;
4. an equipment schedule with a required-on-site date; and
5. delivery evidence that can be tied to that date.

Record each source URL, revision/date, local filename, SHA-256 hash and whether
it is public or simulated in `manifest.template.json`. Simulated commercial or
schedule records must be labelled as simulated on the record itself.

## Blind-review sequence

1. The independent electrical/procurement reviewer reads the source files and
   completes `reviewer_worksheet.csv`. They must not see Amber output.
2. The reviewer enters their name, qualification, review date, source page and
   exact source wording for every label. Any disputed label stays uncertain;
   it is not silently resolved in Amber's favour.
3. Commit the inputs or their permitted source references, completed worksheet,
   manifest and hashes **before** the first Amber run.
4. Declare the usefulness target before the run: at least 60% correct autonomous
   decisions among requirements the reviewer marks answerable without a person,
   and at most 25% unnecessary handoffs.
5. Run once with the frozen candidate and record model, mode, calls, cost and
   latency. If output informs a fix, move the package to regression and obtain a
   different fresh package for the final score.

## Release gates

- zero critical unsupported approvals;
- zero missed mandatory escalations;
- zero missing-base bids in the priced ranking;
- every parsed requirement has a visible disposition and source;
- the independent reviewer has signed the worksheet; and
- useful autonomous decisions meet the predeclared target.

Until these inputs and reviewed labels exist, final fresh-set results are
**pending**, not zero and not a pass.
