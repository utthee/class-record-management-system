import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";

const clamp = (value, max) => Math.min(Math.max(value, 0), max);
const NONE = { row: 0, col: 0, toRow: 0, toCol: 0, mode: "select", draft: "", fillTo: null, isTouched: false };

export function rangeOf(sel) {
  return {
    top: Math.min(sel.row, sel.toRow),
    bottom: Math.max(sel.row, sel.toRow),
    left: Math.min(sel.col, sel.toCol),
    right: Math.max(sel.col, sel.toCol),
  };
}

/**
 * Spreadsheet behavior: which cells are selected, what is being typed, and what
 * keyboard, mouse, copy and paste do. It does not know how scores are saved.
 *
 * - readText(row, col) gives the text of a cell
 * - onCommit(row, col, text) runs when a typed score is entered
 * - onChangeMany(kind, [{ row, col, text }]) runs for paste, clear and fill
 */
export function useGridSelection({ rowCount, colCount, readText, onCommit, onChangeMany, onTyping }) {
  const [sel, setSelState] = useState(NONE);
  const selRef = useRef(sel);
  const drag = useRef(null); // "select" or "fill" while the mouse is held down
  const options = useRef(null);

  useEffect(() => {
    options.current = { rowCount, colCount, readText, onCommit, onChangeMany, onTyping };
  });

  const setSel = useCallback((next) => {
    selRef.current = { ...selRef.current, ...next };
    setSelState(selRef.current);
  }, []);

  const actions = useMemo(() => {
    const isEditing = () => selRef.current.mode !== "select";

    /** Enter what is being typed, if it changed. */
    const commit = () => {
      const { row, col, mode, draft } = selRef.current;
      if (mode === "select") return;
      options.current.onTyping(false);
      if (draft !== options.current.readText(row, col)) options.current.onCommit(row, col, draft);
    };

    const goTo = (row, col, mode = "select", extra) => {
      row = clamp(row, options.current.rowCount - 1);
      col = clamp(col, options.current.colCount - 1);
      setSel({ row, col, toRow: row, toCol: col, mode, draft: options.current.readText(row, col), isTouched: true, ...extra });
    };

    const extendTo = (row, col) =>
      setSel({
        toRow: clamp(row, options.current.rowCount - 1),
        toCol: clamp(col, options.current.colCount - 1),
        mode: "select",
      });

    /** After typing, the next cell is ready to type in too. */
    const moveBy = (rows, cols) => {
      const { row, col } = selRef.current;
      const mode = isEditing() ? "edit" : "select";
      commit();
      goTo(row + rows, col + cols, mode);
    };

    const cellsIn = ({ top, bottom, left, right }, textFor) => {
      const cells = [];
      for (let row = top; row <= bottom; row++) {
        for (let col = left; col <= right; col++) cells.push({ row, col, text: textFor(row, col) });
      }
      return cells;
    };

    const clear = () => {
      const cells = cellsIn(rangeOf(selRef.current), () => "").filter(({ row, col }) => options.current.readText(row, col) !== "");
      if (cells.length > 0) options.current.onChangeMany("clear", cells);
    };

    /** Repeat the selected rows downward, or upward, until `target`. */
    const fill = (source, target) => {
      const height = source.bottom - source.top + 1;
      const isDown = target > source.bottom;
      const area = isDown
        ? { ...source, top: source.bottom + 1, bottom: target }
        : { ...source, top: target, bottom: source.top - 1 };
      const cells = cellsIn(area, (row, col) => {
        const offset = isDown ? (row - source.top) % height : height - 1 - ((source.bottom - row) % height);
        return options.current.readText(source.top + offset, col);
      });
      setSel({ row: Math.min(source.top, area.top), toRow: Math.max(source.bottom, area.bottom), col: source.left, toCol: source.right });
      if (cells.length > 0) options.current.onChangeMany("fill", cells);
    };

    const paste = (text) => {
      const lines = text.replace(/\r/g, "").replace(/\n+$/, "").split("\n").map((line) => line.split("\t"));
      const range = rangeOf(selRef.current);
      const isSingle = lines.length === 1 && lines[0].length === 1;
      const width = Math.max(...lines.map((line) => line.length));
      const area = isSingle
        ? range
        : {
            top: range.top,
            left: range.left,
            bottom: Math.min(range.top + lines.length, options.current.rowCount) - 1,
            right: Math.min(range.left + width, options.current.colCount) - 1,
          };
      setSel({ row: area.top, col: area.left, toRow: area.bottom, toCol: area.right, mode: "select" });
      options.current.onTyping(false);
      options.current.onChangeMany("paste", cellsIn(area, (row, col) => (isSingle ? lines[0][0] : (lines[row - area.top][col - area.left] ?? "")).trim()));
    };

    return { isEditing, commit, goTo, extendTo, moveBy, cellsIn, clear, fill, paste };
  }, [setSel]);

  const setDraft = useCallback((draft) => {
    const { row, col } = selRef.current;
    setSel({ draft });
    options.current.onTyping(draft !== options.current.readText(row, col));
  }, [setSel]);

  const handlers = useMemo(() => {
    const cellAt = (target) => {
      const cell = target.closest?.("[data-row]");
      return cell && { row: Number(cell.dataset.row), col: Number(cell.dataset.col) };
    };
    const arrows = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] };

    const endDrag = () => {
      const { fillTo } = selRef.current;
      if (drag.current === "fill" && fillTo !== null) {
        const source = rangeOf(selRef.current);
        setSel({ fillTo: null });
        if (fillTo < source.top || fillTo > source.bottom) actions.fill(source, fillTo);
      }
      drag.current = null;
      window.removeEventListener("pointerup", endDrag);
    };

    return {
      onPointerDown(e) {
        if (e.pointerType !== "mouse" || e.button !== 0) return;
        if (e.target.dataset.fillHandle !== undefined) {
          e.preventDefault();
          actions.commit();
          setSel({ mode: "select" });
          drag.current = "fill";
          window.addEventListener("pointerup", endDrag);
          return;
        }
        const cell = cellAt(e.target);
        if (!cell || e.target.tagName === "INPUT") return;
        e.preventDefault();
        e.currentTarget.dataset.focused = "true";
        actions.commit();
        if (e.shiftKey) actions.extendTo(cell.row, cell.col);
        else actions.goTo(cell.row, cell.col);
        drag.current = "select";
        window.addEventListener("pointerup", endDrag);
      },
      onPointerOver(e) {
        const cell = drag.current && cellAt(e.target);
        if (!cell) return;
        if (drag.current === "fill") setSel({ fillTo: cell.row });
        else actions.extendTo(cell.row, cell.col);
      },
      onClick(e) {
        const cell = cellAt(e.target);
        if (!cell || e.shiftKey || e.target.dataset.fillHandle !== undefined) return;
        const { row, col, toRow, toCol, mode } = selRef.current;
        if (e.target.tagName === "INPUT") {
          if (mode === "edit") setSel({ mode: "caret" });
          return;
        }
        if (row !== toRow || col !== toCol) return; // the end of dragging over a range
        e.currentTarget.dataset.focused = "true";
        actions.commit();
        flushSync(() => actions.goTo(cell.row, cell.col, "edit"));
      },
      onFocus(e) {
        // The email buttons are in the table too, but are not cells
        if (!cellAt(e.target)) return;
        e.currentTarget.dataset.focused = "true";
        if (!selRef.current.isTouched) setSel({ isTouched: true });
      },
      onBlur(e) {
        if (e.currentTarget.contains(e.relatedTarget)) return;
        delete e.currentTarget.dataset.focused;
        actions.commit();
        setSel({ mode: "select" });
      },
      onKeyDown(e) {
        if (!cellAt(e.target)) return;
        const sel = selRef.current;
        const isEditing = actions.isEditing();
        const isCommand = e.ctrlKey || e.metaKey;
        const arrow = arrows[e.key];

        if (isCommand && e.key.toLowerCase() === "d") {
          const range = rangeOf(sel);
          actions.commit();
          setSel({ mode: "select" });
          if (range.bottom > range.top) actions.fill({ ...range, bottom: range.top }, range.bottom);
        } else if (isCommand && e.key.toLowerCase() === "a" && !isEditing) {
          setSel({ row: 0, col: 0, toRow: options.current.rowCount - 1, toCol: options.current.colCount - 1 });
        } else if (isCommand || e.altKey) {
          return;
        } else if (e.key === "Enter") {
          if (isEditing) actions.moveBy(e.shiftKey ? -1 : 1, 0);
          else actions.goTo(sel.row, sel.col, "edit");
        } else if (e.key === "F2") {
          if (isEditing) setSel({ mode: "caret" });
          else actions.goTo(sel.row, sel.col, "caret");
        } else if (e.key === "Escape") {
          if (!isEditing) return;
          options.current.onTyping(false);
          setSel({ mode: "select" });
        } else if (e.key === "Tab") {
          // When not typing, Tab leaves the table as usual
          const isLast = e.shiftKey ? sel.row === 0 && sel.col === 0 : sel.row === options.current.rowCount - 1 && sel.col === options.current.colCount - 1;
          if (!isEditing || isLast) return;
          const next = sel.row * options.current.colCount + sel.col + (e.shiftKey ? -1 : 1);
          actions.commit();
          actions.goTo(Math.floor(next / options.current.colCount), next % options.current.colCount, "edit");
        } else if (arrow) {
          if (sel.mode === "caret" && arrow[0] === 0) return;
          if (e.shiftKey && !isEditing) actions.extendTo(sel.toRow + arrow[0], sel.toCol + arrow[1]);
          else if (e.shiftKey && arrow[0] === 0) return;
          else actions.moveBy(...arrow);
        } else if (!isEditing && (e.key === "Delete" || e.key === "Backspace")) {
          actions.clear();
        } else if (!isEditing && e.key.length === 1 && e.key !== " ") {
          // Typing on a selected cell replaces its score
          actions.goTo(sel.row, sel.col, "edit");
          setDraft(e.key);
          setSel({ mode: "caret" });
        } else {
          return;
        }
        e.preventDefault();
      },
      onCopy(e) {
        if (actions.isEditing()) return;
        const range = rangeOf(selRef.current);
        const lines = [];
        for (let row = range.top; row <= range.bottom; row++) {
          const texts = actions.cellsIn({ ...range, top: row, bottom: row }, options.current.readText);
          lines.push(texts.map(({ text }) => text).join("\t"));
        }
        e.clipboardData.setData("text/plain", lines.join("\n"));
        e.preventDefault();
      },
      onPaste(e) {
        const text = e.clipboardData.getData("text/plain");
        const hasMany = /[\t\n]/.test(text.replace(/\n+$/, ""));
        if (actions.isEditing() && !hasMany) return; // an ordinary paste into the text box
        e.preventDefault();
        if (text) actions.paste(text);
      },
    };
  }, [actions, setDraft, setSel]);

  const reset = useCallback(() => setSel(NONE), [setSel]);
  return { sel, handlers, setDraft, reset, goTo: actions.goTo, commit: actions.commit };
}
