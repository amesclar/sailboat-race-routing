// What the page owes a crew before they sail a plan (SCRUM-823).
//
// The credit line already ends with "Not for navigation" because the chart licences ask for it, and
// nothing explained what that means for the route drawn over the chart. This is that explanation:
// one sentence, in the place the plan is read, in the app's own words rather than a licence's.
//
// The route carried in the GPX has its own shorter line (`app.exports.NOT_A_NAVIGATION_INSTRUCTION`)
// because a plotter shows a one-line description, not a paragraph. That is a second rendering of
// this notice, not a second notice: `docs/navigation-notice.md` holds both wordings and why they
// differ, and both are asserted by a test.

/** The sentence under the course, whenever a plan is on screen. */
export const PLAN_IS_NOT_NAVIGATION =
  "Planned routes are suggestions, not navigation instructions. They are computed over public " +
  "chart and forecast services that are not for navigation; check the plan against current charts " +
  "and Notices to Mariners before you use it.";
