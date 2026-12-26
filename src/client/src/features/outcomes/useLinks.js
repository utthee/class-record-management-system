import { useCallback, useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api } from "../../api/client";
import { withLink } from "../../lib/programOutcomes";

/**
 * The links of a class, saved with every tick. Quick changes of one box are sent one
 * after another, so the last one always wins. A box goes back if it could not be saved.
 */
export function useLinks(section, data) {
  const [programs, setPrograms] = useState(data.programs);
  const [saving, setSaving] = useState(0);
  const [hasSaved, setHasSaved] = useState(false);
  const boxes = useRef(new Map()); // the wanted state of each box that is being saved

  // Closing the page now could lose a tick
  useEffect(() => {
    if (saving === 0) return;
    const warn = (e) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [saving]);

  const setLink = useCallback(async (outcome, learningOutcome, isLinked) => {
    const key = `${outcome.id}/${learningOutcome.code}`;
    const show = (value) => setPrograms((current) => withLink(current, outcome.id, learningOutcome.code, value));
    show(isLinked);
    const isRunning = boxes.current.has(key);
    boxes.current.set(key, isLinked);
    if (isRunning) return;

    let saved = !isLinked;
    setSaving((count) => count + 1);
    try {
      while (boxes.current.get(key) !== saved) {
        const wanted = boxes.current.get(key);
        await api.put("/api/section/program_outcomes/link", {
          ...section, code: learningOutcome.code, description: learningOutcome.description, program_outcome_id: outcome.id, is_linked: wanted,
        });
        saved = wanted;
      }
      setHasSaved(true);
    } catch (error) {
      show(saved);
      toast.error(`LO${learningOutcome.code} and ${outcome.code}: ${error.message}`);
    }
    boxes.current.delete(key);
    setSaving((count) => count - 1);
  }, [section]);

  return { programs, setLink, status: saving > 0 ? "Saving…" : hasSaved ? "All changes saved" : "" };
}
