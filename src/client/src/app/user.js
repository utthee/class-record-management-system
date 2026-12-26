/**
 * Flask only remembers the ID and email of the signed-in teacher. The name and
 * photo come from Google at sign-in, so they are kept in this browser.
 */
const KEY = "user";

export function saveUser(user) {
  try {
    localStorage.setItem(KEY, JSON.stringify(user));
  } catch {
    // The email is shown instead of the name
  }
}

export function forgetUser() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Nothing was saved
  }
}

export function userFrom(session) {
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(KEY));
  } catch {
    // Fall through to the email
  }
  if (saved?.email === session.email && saved.name) return saved;
  return { email: session.email, name: session.email.split("@")[0], picture: "" };
}
