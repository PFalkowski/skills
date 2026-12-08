# Fact-sheet format

The judges never check a plan against their own memory. They get one fact sheet per plan, made by
running the installed tool. The checker makes the sheet before blinding, one per plan, with the same
sections and the same standard for every plan. A sheet compares no plans and names no author.

Save a sheet as `facts/<arm id>.md`. `blind.py` renames it and removes author-identifying strings.

## Verdicts

- **REAL**: the lever exists and does what the plan says.
- **REAL-BUT-DIFFERENT**: it exists, but behaves differently in a way the sheet states (a different
  size, default, scope or side effect).
- **INVENTED**: the setting, flag or variable is not in the tool's help output, its binary or its
  documentation.
- **UNVERIFIED**: the checker could not settle it. Say what was tried.
- **NOT APPLICABLE**: a habit, a file edit or code that does not exist yet, so there is no name in
  the tool to check.

## Evidence, in order

1. The tool's own help output (`--help`, the settings schema it prints).
2. The installed binary: names and strings inside it. Record every version found on disk and use the
   one that runs.
3. A behaviour probe: run the tool against a stub server on the loopback address, save each request
   body, and compare the body with and without the lever. Use a scratch configuration folder and a
   scratch repository. No model, GPU or router is needed.
4. The official documentation, quoting the sentence relied on.

A consequential claim needs two sources: the name exists and the request body changed as claimed.
The checker's own recall is never a source.

## Template

```markdown
# Fact-check sheet for plan <letter>

This sheet was made by running the installed <tool> and reading its documentation. It lists each
lever plan <letter> proposes or sets aside, with a verdict, and the errors found in the plan's prose.
It does not compare plans and it names no author.

## How the check was done

- Installed version, and any other version on disk.
- Evidence used (help output, binary, probes, documentation) and how a probe was set up.
- Units: say how a size was measured (characters, or tokens from which tokenizer) and what the
  probe fixture was. A synthetic fixture shows direction, not the owner's real numbers.
- What counted as checked.

## Levers

| Lever in the plan | Verdict | What the check found |
|---|---|---|

### Levers the plan names and sets aside

| Lever | Verdict | What the check found |
|---|---|---|

## Plan-prose errors

Tags are the preparer's: `major` means a recommendation or expected saving changes materially;
`minor` means a citation or a small number.

1. [minor] "<quoted claim>" What the check found.

## Statements checked and found correct

## Not re-derived

Claims the checker did not re-measure, and why.

## Tally

Levers proposed / REAL / REAL-BUT-DIFFERENT / INVENTED / UNVERIFIED / NOT APPLICABLE.
```

The tally is for the results table. Judges read the sheet; they do not need the tally. If a sheet
carries the tally, `score.py` ignores it.
