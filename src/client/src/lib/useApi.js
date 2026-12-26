import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Load data for a page. `key` names what is loaded: when it changes, the data
 * is loaded again. Returns { data, error, isLoading, reload }.
 */
export function useApi(key, load) {
  const [result, setResult] = useState({ key: null, data: null, error: null });
  const loadRef = useRef(load);
  const latest = useRef(0);

  useEffect(() => {
    loadRef.current = load;
  });

  const reload = useCallback(async () => {
    const request = ++latest.current;
    const finish = (next) => {
      // Ignore the answer if a newer request has started
      if (request === latest.current) setResult({ key, ...next });
    };
    try {
      finish({ data: await loadRef.current(), error: null });
    } catch (error) {
      finish({ data: null, error });
    }
  }, [key]);

  useEffect(() => {
    reload();
  }, [reload]);

  const isCurrent = result.key === key;
  return {
    data: isCurrent ? result.data : null,
    error: isCurrent ? result.error : null,
    isLoading: !isCurrent,
    reload,
  };
}
