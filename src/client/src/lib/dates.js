/** How dates are shown. */

export const longDate = (isoDate) =>
  new Date(`${isoDate}T00:00`).toLocaleDateString("en-PH", { month: "long", day: "numeric", year: "numeric" });

export const shortDate = (date) => new Date(date).toLocaleDateString("en-PH", { month: "short", day: "numeric", year: "numeric" });

/** The date of today, as "December 28, 2026". */
export const today = () => new Date().toLocaleDateString("en-PH", { dateStyle: "long" });

export const dateAndTime = (date) => new Date(date).toLocaleString("en-PH", { dateStyle: "medium", timeStyle: "short" });
