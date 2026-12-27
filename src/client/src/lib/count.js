/** "1 student" or "2 students" */
export const count = (number, one, many = `${one}s`) => `${number} ${number === 1 ? one : many}`;
