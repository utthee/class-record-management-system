import { Download, FileUp } from "lucide-react";
import { useRef, useState } from "react";
import Button from "../../components/ui/Button";
import { cn } from "../../lib/cn";
import { TEMPLATE } from "../../lib/csv";

export function TemplateButton() {
  const download = () => {
    const url = URL.createObjectURL(new Blob([TEMPLATE], { type: "text/csv;charset=utf-8" }));
    const link = Object.assign(document.createElement("a"), { href: url, download: "students-template.csv" });
    link.click();
    URL.revokeObjectURL(url);
  };
  return <Button icon={Download} onClick={download}>Download template</Button>;
}

/** Choose or drop a CSV file. */
export function FilePicker({ fileName, onChoose }) {
  const [isDragging, setIsDragging] = useState(false);
  const input = useRef(null);
  return (
    <>
      <button
        type="button"
        onClick={() => input.current.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragging(false);
          if (e.dataTransfer.files[0]) onChoose(e.dataTransfer.files[0]);
        }}
        className={cn(
          "flex w-full flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-6 py-8 text-center transition-colors",
          isDragging ? "border-maroon bg-maroon-tint" : "border-line-strong hover:bg-ground",
        )}
      >
        <FileUp size={30} aria-hidden="true" className="text-ink-soft" />
        <span className="font-semibold break-all">{fileName ?? "Choose a CSV file or drop it here"}</span>
        {fileName && <span className="text-sm text-ink-soft">Choose a different file</span>}
      </button>
      <input
        ref={input}
        type="file"
        accept=".csv"
        aria-label="CSV file"
        tabIndex={-1}
        className="sr-only"
        onChange={(e) => {
          if (e.target.files[0]) onChoose(e.target.files[0]);
          e.target.value = "";
        }}
      />
    </>
  );
}
