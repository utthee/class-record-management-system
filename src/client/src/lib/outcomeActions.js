/** Changes to the list of outcomes in a useForm form, with its messages as outcome0, outcome1 and so on. */
export function outcomeActions({ values, set }) {
  return {
    change: (index, text) => {
      set("outcomes", values.outcomes.map((old, i) => (i === index ? text : old)));
      set(`outcome${index}`, undefined);
    },
    remove: (index) => {
      set("outcomes", values.outcomes.filter((_, i) => i !== index));
      values.outcomes.forEach((_, i) => set(`outcome${i}`, undefined));
    },
    add: () => set("outcomes", [...values.outcomes, ""]),
  };
}
