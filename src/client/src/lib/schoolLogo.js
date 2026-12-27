import { useEffect, useState } from "react";
import { api } from "../api/client";

const LONGEST_WAIT = 4000;
let found; // asked once, until the page is loaded again

async function load() {
  const { logo } = await api.get("/api/school-logo");
  if (!logo) return null;
  const image = new Image();
  image.src = logo.url;
  await image.decode();
  return logo;
}

/** The logo of the school with its url and size, when the picture is ready to show. Null if there is none, or it can't load. */
export function loadSchoolLogo() {
  found ??= Promise.race([load(), new Promise((resolve) => setTimeout(resolve, LONGEST_WAIT, null))]).catch(() => null);
  return found;
}

/** The same in a component. It is undefined until this is known. */
export function useSchoolLogo() {
  const [logo, setLogo] = useState();
  useEffect(() => {
    let isOpen = true;
    loadSchoolLogo().then((result) => isOpen && setLogo(result));
    return () => {
      isOpen = false;
    };
  }, []);
  return logo;
}
