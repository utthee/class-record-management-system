import { CircleQuestionMark, EllipsisVertical, FileSpreadsheet, Mail, NotebookPen, Printer, SearchX, UsersRound } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { api } from "../../api/client";
import { useSession } from "../../app/sessionContext";
import Button, { IconButton } from "../../components/ui/Button";
import Dialog from "../../components/ui/Dialog";
import LeaveGuard from "../../components/ui/LeaveGuard";
import Menu from "../../components/ui/Menu";
import SaveStatus from "../../components/ui/SaveStatus";
import SearchField from "../../components/ui/SearchField";
import Select from "../../components/ui/Select";
import { EmptyState, ErrorState, Skeleton } from "../../components/ui/States";
import TabPage, { ViewSwitch } from "../../components/ui/TabPage";
import UnsavedList from "../../components/ui/UnsavedList";
import { groupByCategory } from "../../lib/assessments";
import { classApi, classUrl } from "../../lib/classes";
import { cn } from "../../lib/cn";
import { finalGrade, INCOMPLETE } from "../../lib/labels";
import { matchesStudent, sortStudents } from "../../lib/students";
import { useApi } from "../../lib/useApi";
import { useUndo } from "../../lib/useUndo";
import WeightNotice from "../assessments/WeightNotice";
import { useClass } from "../classes/useClass";
import LearningOutcomesView from "../outcomes/LearningOutcomesView";
import ProgramOutcomesView from "../outcomes/ProgramOutcomesView";
import EmailDialog from "./EmailDialog";
import { exportClass } from "./exportClass";
import { loadReport } from "./gradeReport";
import GradeTable from "./GradeTable";
import { gradeWarnings } from "./gradeWarnings";
import HighScoreNotice from "./HighScoreNotice";
import PrintReport from "./PrintReport";
import ReportDialog from "./ReportDialog";
import ReviewZerosDialog from "./ReviewZerosDialog";
import { ScoreBook } from "./scoreBook";
import { useGridSelection } from "./useGridSelection";

const DONE = { paste: "Pasted", clear: "Cleared", fill: "Filled" };

async function loadGrades(classInfo) {
  const [record, { assessments, categories }] = await Promise.all([
    api.get(classApi(classInfo, "grades")),
    api.get(classApi(classInfo, "assessments")),
  ]);
  if (!record.assessments || !record.class_records) return { assessments, categories, students: [], book: null };
  const enrollments = new Map(record.class_records.map((row) => [row.student_number, row.enrollment_id]));
  return {
    assessments,
    categories,
    students: sortStudents(record.class_records),
    book: new ScoreBook({
      rows: record.class_records,
      assessments: record.assessments,
      save: ({ studentId, title, ...score }) =>
        api.put(classApi(classInfo, "scores"), { enrollment_id: enrollments.get(studentId), assessment_id: record.assessments[title].id, ...score }),
    }),
  };
}

const VIEWS = [
  { id: "scores", label: "Scores" },
  { id: "outcomes", label: "Learning outcomes", short: "LO results" },
  { id: "programs", label: "Program outcomes", short: "PO results" },
];

function Gradebook({ classInfo, details, assessments, categories, students, book, reload, reloadDetails }) {
  const { user, classes } = useSession();
  const [view, setView] = useState("scores");
  const [recipients, setRecipients] = useState(null);
  const [report, setReport] = useState(null);
  const [question, setQuestion] = useState(null); // { action: "print" or "export", warnings }
  const [isExporting, setIsExporting] = useState(false);
  const [zerosToReview, setZerosToReview] = useState(null);
  const oldZeroCount = useSyncExternalStore(book.subscribe, () => book.getOldZeros().length);
  const highCount = useSyncExternalStore(book.subscribe, () => book.getHighScores().length);
  const reloadClasses = classes.reload;
  const knownCount = useRef(highCount);
  useEffect(() => {
    // Home counts these too
    if (knownCount.current !== highCount) reloadClasses();
    knownCount.current = highCount;
  }, [highCount, reloadClasses]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [pendingClear, setPendingClear] = useState(null);
  const [blockedAction, setBlockedAction] = useState(null);

  const allGroups = useMemo(() => groupByCategory({ categories, assessments }), [categories, assessments]);
  const groups = useMemo(() => allGroups.filter((group) => category === "all" || String(group.category.id) === category), [allGroups, category]);
  const columns = useMemo(
    () => groups.flatMap(({ items }) => items.map((item, index) => ({ ...item, isGroupEnd: index === items.length - 1 }))),
    [groups],
  );
  const shown = useMemo(() => students.filter((student) => matchesStudent(student, search)), [students, search]);

  const nameOf = (studentId) => {
    const student = students.find(({ student_number }) => student_number === studentId);
    return `${student.first_name} ${student.last_name}`;
  };

  const showUndo = useUndo(book);
  const applyMany = (kind, cells) => {
    const undo = book.setScores(
      cells.map(({ row, col, text }) => ({ studentId: shown[row].student_number, title: columns[col].title, text })),
    );
    showUndo(`${DONE[kind]} ${cells.length} ${cells.length === 1 ? "score" : "scores"}`, undo);
  };

  const grid = useGridSelection({
    rowCount: shown.length,
    colCount: columns.length,
    readText: (row, col) => (shown[row] && columns[col] ? book.getCell(shown[row].student_number, columns[col].title).text : ""),
    onCommit: (row, col, text) => book.setScore(shown[row].student_number, columns[col].title, text),
    onChangeMany: (kind, cells) => {
      if (kind === "clear" && cells.length > 1) setPendingClear(cells);
      else applyMany(kind, cells);
    },
    onTyping: (typing) => book.setTyping(typing),
  });

  const changeFilter = (setFilter) => (value) => {
    grid.reset();
    setFilter(value);
  };

  /** Opens one score in the table, from any view. */
  const editScore = (studentId, title) => {
    setView("scores");
    changeFilter(setSearch)("");
    setCategory("all");
    const row = students.findIndex(({ student_number }) => student_number === studentId);
    const col = allGroups.flatMap(({ items }) => items).findIndex((item) => item.title === title);
    // Wait until the filters are cleared, so the cell exists
    setTimeout(() => {
      document.querySelector("[role=grid]").dataset.focused = "true";
      grid.goTo(row, col, "edit");
    });
  };
  const showFirstInvalid = () => {
    const { studentId, title } = book.getUnsaved().find(({ status }) => status === "invalid");
    editScore(studentId, title);
  };
  const correct = ({ student_number, title }) => editScore(student_number, title);

  /** Printing, exporting and emailing need every score to be saved first. */
  const whenSaved = (label, action) => () => {
    if (book.getUnsaved().length > 0) setBlockedAction(label);
    else action();
  };

  const warningsFor = (list, showsSoFar = true) => {
    const ids = new Set(list.map(({ student_number }) => student_number));
    return gradeWarnings({
      categories,
      showsSoFar,
      incomplete: [...ids].filter((id) => book.getRow(id).isIncomplete).length,
      missing: [...ids].reduce((sum, id) => sum + book.getRow(id).missing.length, 0),
      oldZeros: book.getOldZeros().filter(({ studentId }) => ids.has(studentId)).length,
      highScores: book.getHighScores().filter(({ student_number }) => ids.has(student_number)).length,
    });
  };
  const reviewZeros = whenSaved("review old zeros", () => setZerosToReview(book.getOldZeros().map((item) => ({
    ...item,
    enrollment_id: students.find(({ student_number }) => student_number === item.studentId).enrollment_id,
    assessment_id: assessments.find(({ title }) => title === item.title).id,
  }))));

  // The Overview links to what needs attention: ?assessment=Quiz 1 for the first student without a score, with
  // &student=12 for the score of one enrollment, and ?review=zeros. It happens once, also after going back
  const [params, setParams] = useSearchParams();
  const openLink = useRef(null);
  useEffect(() => {
    openLink.current = () => {
      if (params.get("review") === "zeros" && oldZeroCount > 0) reviewZeros();
      const title = params.get("assessment");
      if (!assessments.some((item) => item.title === title)) return;
      const chosen = params.has("student")
        ? students.find(({ enrollment_id }) => String(enrollment_id) === params.get("student"))
        : students.find(({ student_number }) => book.getCell(student_number, title).text === "");
      if (chosen) editScore(chosen.student_number, title);
    };
  });
  const hasLink = params.has("review") || params.has("assessment");
  useEffect(() => {
    if (!hasLink) return;
    openLink.current();
    setParams({}, { replace: true });
  }, [hasLink, setParams]);

  const openReport = async () => {
    setQuestion(null);
    try {
      setReport(await loadReport(classInfo));
    } catch (error) {
      toast.error(error.message);
    }
  };
  const downloadExcel = async () => {
    setQuestion(null);
    setIsExporting(true);
    try {
      toast.success(`Exported ${await exportClass(classInfo)}`);
    } catch (error) {
      toast.error(error.message);
    }
    setIsExporting(false);
  };
  const REPORTS = { print: openReport, export: downloadExcel };
  /** Asks first if there is something to know about these grades. */
  const start = (action) => whenSaved(action, () => {
    const warnings = warningsFor(students, action !== "print");
    if (warnings.length > 0) setQuestion({ action, warnings });
    else REPORTS[action]();
  });
  const print = start("print");
  const exportExcel = () => !isExporting && start("export")();
  const finishPrint = useCallback(() => setReport(null), []);
  const emailTo = (list) => whenSaved("email grades", () => setRecipients(list))();
  const emailAll = () => emailTo(students);
  const closeEmail = (hasDismissed) => {
    setRecipients(null);
    if (hasDismissed) reload();
  };

  return (
    <TabPage isWide>
      <ViewSwitch views={VIEWS} value={view} onChange={setView} />
      {view === "outcomes" && <LearningOutcomesView classInfo={classInfo} nameOf={nameOf} onCorrect={correct} onTargetsChanged={reloadDetails} />}
      {view === "programs" && <ProgramOutcomesView classInfo={classInfo} nameOf={nameOf} onCorrect={correct} />}
      <div className={cn("mt-4", view !== "scores" && "hidden")}>
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex w-full items-center gap-1 sm:w-auto sm:max-w-64 sm:min-w-44 sm:flex-1">
            <SearchField label="Search students" value={search} onChange={changeFilter(setSearch)} className="min-w-0 flex-1" />
            <div className="sm:hidden">
              <Menu
                trigger={<IconButton icon={EllipsisVertical} label="Grade options" className="-mr-2" />}
                items={[
                  { label: "Print", icon: Printer, onSelect: print },
                  { label: "Export to Excel", icon: FileSpreadsheet, onSelect: exportExcel },
                  { label: "Email grades", icon: Mail, onSelect: emailAll },
                ]}
              />
            </div>
          </div>
          <Select
            aria-label="Category"
            value={category}
            onChange={changeFilter(setCategory)}
            options={[{ value: "all", label: "All categories" }, ...allGroups.map(({ category: { id, name } }) => ({ value: String(id), label: name }))]}
          />
          <SaveStatus book={book} noun="score" onReview={showFirstInvalid} />
          <div className="hidden gap-3 sm:flex lg:ml-auto">
            <Button icon={Printer} onClick={print}>Print</Button>
            {/* It stays focusable while it works, so the keyboard does not lose its place */}
            <Button icon={FileSpreadsheet} onClick={exportExcel} aria-disabled={isExporting}>{isExporting ? "Exporting…" : "Export to Excel"}</Button>
            <Button icon={Mail} onClick={emailAll}>Email grades</Button>
          </div>
        </div>

        <div className="pt-4 empty:hidden"><WeightNotice classInfo={classInfo} categories={categories} /></div>
        {highCount > 0 && <div className="pt-4"><HighScoreNotice scores={book.getHighScores()} nameOf={nameOf} onCorrect={correct} /></div>}
        {oldZeroCount > 0 && (
          <div className="pt-4">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-2xl bg-warn-tint px-4 py-3 text-warn">
              <CircleQuestionMark size={22} aria-hidden="true" className="shrink-0" />
              <p className="min-w-56 flex-1">
                <strong className="font-semibold">{oldZeroCount} old {oldZeroCount === 1 ? "zero" : "zeros"} to review.</strong>{" "}
                {oldZeroCount === 1 ? "It" : "They"} may be missing scores. Until you decide, {oldZeroCount === 1 ? "it counts" : "they count"} as 0.
              </p>
              <Button onClick={reviewZeros}>Review</Button>
            </div>
          </div>
        )}

        <div className="pt-4">
          {shown.length === 0 ? (
            <EmptyState icon={SearchX} title="No matches" text={`No student in this class matches “${search}”.`} />
          ) : (
            <GradeTable
              book={book}
              students={shown}
              groups={groups}
              columns={columns}
              attendance={categories.find(({ is_attendance }) => is_attendance)}
              grid={grid}
              onEmail={(student) => emailTo([student])}
            />
          )}
        </div>
        <p className="pt-3 text-ink-soft">Until all counted work is scored, the {finalGrade} is {INCOMPLETE}. The result so far leaves out work that is not scored yet (–). Enter 0 for work that was never submitted.</p>
      </div>

      <Dialog
        open={pendingClear !== null}
        onClose={() => setPendingClear(null)}
        title={`Clear ${pendingClear?.length} scores?`}
        description="They will count as not scored yet and be left out of the grade. You can undo this right after."
        footer={
          <>
            <Button onClick={() => setPendingClear(null)}>Keep scores</Button>
            <Button
              variant="primary"
              onClick={() => {
                applyMany("clear", pendingClear);
                setPendingClear(null);
              }}
            >
              Clear scores
            </Button>
          </>
        }
      />
      <Dialog
        open={blockedAction !== null}
        onClose={() => setBlockedAction(null)}
        title={`Save these scores before you ${blockedAction}`}
        description="Fix or retry them, then try again."
        footer={<Button variant="primary" onClick={() => setBlockedAction(null)}>Back to scores</Button>}
      >
        <UnsavedList items={book.getUnsaved()} nameOf={nameOf} />
      </Dialog>
      {recipients && <EmailDialog classInfo={classInfo} details={details} students={recipients} warnings={warningsFor(recipients)} onClose={closeEmail} />}
      {zerosToReview && (
        <ReviewZerosDialog
          classInfo={classInfo}
          items={zerosToReview}
          nameOf={nameOf}
          onClose={(hasChanged) => {
            setZerosToReview(null);
            if (hasChanged) reload();
          }}
        />
      )}
      {question && <ReportDialog {...question} onConfirm={REPORTS[question.action]} onClose={() => setQuestion(null)} />}
      {report && <PrintReport classInfo={classInfo} courseName={details.course_name} students={report.students} minimums={report.minimums} categories={report.categories} teacher={user.name} onDone={finishPrint} />}
      <LeaveGuard key={classUrl(classInfo)} book={book} nameOf={nameOf} />
    </TabPage>
  );
}

export default function GradesTab() {
  const { classInfo, details, reloadDetails } = useClass();
  const { data, error, isLoading, reload } = useApi(classUrl(classInfo), () => loadGrades(classInfo));

  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (isLoading) return <TabPage isWide><div className="space-y-3"><Skeleton className="h-11 max-w-md" label="Loading grades" /><Skeleton className="h-96" /></div></TabPage>;
  if (!data.book) {
    const needsWork = data.assessments.length === 0;
    return (
      <EmptyState
        icon={needsWork ? NotebookPen : UsersRound}
        title={needsWork ? "Add classwork first" : "Add students first"}
        text={needsWork ? "Each exam, quiz, or activity becomes a column here." : "Each student becomes a row here."}
        action={
          <Link to={classUrl(classInfo, needsWork ? "classwork" : "people")} className="inline-flex min-h-11 items-center rounded-full bg-maroon px-5 font-semibold text-white hover:bg-maroon-deep">
            {needsWork ? "Go to Classwork" : "Go to People"}
          </Link>
        }
      />
    );
  }
  return <Gradebook key={classUrl(classInfo)} classInfo={classInfo} details={details} {...data} reload={reload} reloadDetails={reloadDetails} />;
}
