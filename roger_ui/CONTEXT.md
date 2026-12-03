# Roger design layer

This folder owns presentation, not course or assignment logic. The app calls
`apply_design()` once and `header()` with the existing original character image.
The CSS uses named Roger containers and a few Streamlit widget selectors tested
against the pinned Streamlit version. It is not a published or general-purpose SDK.

## Design brief

Subject: a student's reading desk. Job: open a reading and write one's own notes.
Use the original warm paper canvas, forest-green ink, serif course titles and
patterned covers. Reserve white surfaces for documents and notes. Use Avenir Next or system fallbacks for
labels; the PDF keeps its original typography. Roger’s original retriever artwork
anchors the header. No monogram sidebar, dashboard metrics, decorative gradients,
floating cards, large marketing headline or invented product language.

The visual designer responsibility is to make the next action obvious, maintain
readable hierarchy, handle empty/error/loading states and review desktop/phone
captures. Engineering owns application state, session isolation, bounded work,
keyboard behavior and version compatibility. These are review responsibilities,
not extra persistent agents or a claim that someone was hired. Brandon reviews
the visual result and approves the final class-project scope before publication.

## Change review

Read this brief and the current entry before changing the look. Keep behavior
tests passing. Inspect the actual PDF and note interaction, keyboard focus and
mobile view. Record findings in the existing Streamlit transition record, not a
duplicate design report. Do not hide errors or add fake loading progress. A
Streamlit dependency upgrade must retest the selectors used here.

The notes panel uses a Streamlit fragment, so its widget interactions rerun only
that panel. Custom components v2 are an option when a native widget proves
insufficient, but are not an automatic reason to add a frontend build pipeline.
