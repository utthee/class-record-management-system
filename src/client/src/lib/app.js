import app from "./app.json" with { type: "json" };

/**
 * What the app is called. The words are only in app.json, which Flask reads too, in src/utils/app_name.py.
 * The README has to say the same: tests/test_app_name.py checks it.
 */
export const { name: APP_NAME, full_name: FULL_NAME, tagline: TAGLINE, note: STUDENT_NOTE } = app;

/** For the tab of the browser. */
export const pageTitle = (title) => `${title} | ${APP_NAME}`;
