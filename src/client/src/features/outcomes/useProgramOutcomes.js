import { api } from "../../api/client";
import { classApi, classUrl } from "../../lib/classes";
import { useApi } from "../../lib/useApi";

/** The learning outcomes of a class with their links, and the results per program. */
export const useProgramOutcomes = (section) =>
  useApi(classUrl(section, "program-outcomes"), () => api.get(classApi(section, "outcomes")));
