/** The signed-in user from Flask. Someone without a name is shown by their email. */
export const userFrom = (user) => ({ ...user, name: user.name || user.email.split("@")[0] });

export const isAdmin = (user) => user.role === "admin";
