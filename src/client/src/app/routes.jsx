import { createBrowserRouter, Navigate } from "react-router-dom";
import AdminLayout from "../features/admin/AdminLayout";
import CatalogImportPage from "../features/admin/catalog/CatalogImportPage";
import CatalogReviewPage from "../features/admin/catalog/CatalogReviewPage";
import ChangeLogTab from "../features/admin/changeLog/ChangeLogTab";
import CourseOutcomesPage from "../features/admin/courses/CourseOutcomesPage";
import CoursePage from "../features/admin/courses/CoursePage";
import CoursesTab from "../features/admin/courses/CoursesTab";
import GeneralEducationPage from "../features/admin/programs/GeneralEducationPage";
import ProgramFormPage from "../features/admin/programs/ProgramFormPage";
import ProgramPage from "../features/admin/programs/ProgramPage";
import ProgramsTab from "../features/admin/programs/ProgramsTab";
import DefaultScalePage from "../features/admin/settings/DefaultScalePage";
import SettingsTab from "../features/admin/settings/SettingsTab";
import StudentImportPage from "../features/admin/students/StudentImportPage";
import StudentsTab from "../features/admin/students/StudentsTab";
import TeachersTab from "../features/admin/teachers/TeachersTab";
import CategoriesPage from "../features/assessments/CategoriesPage";
import ClassworkTab from "../features/assessments/ClassworkTab";
import AttendanceSettingsPage from "../features/attendance/AttendanceSettingsPage";
import AttendanceTab from "../features/attendance/AttendanceTab";
import LoginPage from "../features/auth/LoginPage";
import ClassFormPage from "../features/classes/ClassFormPage";
import ClassLayout from "../features/classes/ClassLayout";
import DeletedClassesPage from "../features/classes/DeletedClassesPage";
import OverviewTab from "../features/overview/OverviewTab";
import GradesTab from "../features/grades/GradesTab";
import ClassScalePage from "../features/grades/gradingScale/ClassScalePage";
import HomePage from "../features/home/HomePage";
import OutcomesTab from "../features/outcomes/OutcomesTab";
import ProfilePage from "../features/profile/ProfilePage";
import ClassStudentImportPage from "../features/students/ClassStudentImportPage";
import PeopleTab from "../features/students/PeopleTab";
import App from "./App";
import { CrashPage, NotFoundPage } from "./ErrorPages";
import OldClassLink from "./OldClassLink";

export const router = createBrowserRouter([
  { path: "/login", element: <LoginPage />, errorElement: <CrashPage /> },
  {
    element: <App />,
    errorElement: <CrashPage />,
    children: [
      { index: true, element: <Navigate to="/dashboard" replace /> },
      { path: "dashboard", element: <HomePage /> },
      { path: "profile", element: <ProfilePage /> },
      { path: "admin/programs/import", element: <CatalogImportPage /> },
      { path: "admin/programs/new", element: <ProgramFormPage key="new" /> },
      { path: "admin/courses/:courseId/outcomes", element: <CourseOutcomesPage /> },
      { path: "admin/students/import", element: <StudentImportPage /> },
      { path: "admin/settings/scale", element: <DefaultScalePage /> },
      { path: "admin/programs/:programId/setup", element: <ProgramFormPage key="setup" /> },
      {
        path: "admin",
        element: <AdminLayout />,
        children: [
          { index: true, element: <Navigate to="teachers" replace /> },
          { path: "teachers", element: <TeachersTab /> },
          { path: "students", element: <StudentsTab /> },
          { path: "programs", element: <ProgramsTab /> },
          { path: "programs/review", element: <CatalogReviewPage /> },
          { path: "programs/general-education", element: <GeneralEducationPage /> },
          { path: "programs/:programId", element: <ProgramPage /> },
          { path: "courses", element: <CoursesTab /> },
          { path: "courses/:courseId", element: <CoursePage /> },
          { path: "settings", element: <SettingsTab /> },
          { path: "log", element: <ChangeLogTab /> },
        ],
      },
      { path: "classes/deleted", element: <DeletedClassesPage /> },
      { path: "classes/new", element: <ClassFormPage /> },
      { path: "classes/:classId/edit", element: <ClassFormPage /> },
      { path: "classes/:classId/import", element: <ClassStudentImportPage /> },
      { path: "classes/:classId/attendance/settings", element: <AttendanceSettingsPage /> },
      { path: "classes/:classId/categories", element: <CategoriesPage /> },
      { path: "classes/:classId/scale", element: <ClassScalePage /> },
      {
        path: "classes/:classId",
        element: <ClassLayout />,
        children: [
          { index: true, element: <Navigate to="overview" replace /> },
          { path: "overview", element: <OverviewTab /> },
          { path: "classwork", element: <ClassworkTab /> },
          { path: "people", element: <PeopleTab /> },
          { path: "attendance", element: <AttendanceTab /> },
          { path: "grades", element: <GradesTab /> },
          { path: "outcomes", element: <OutcomesTab /> },
        ],
      },
      // Old addresses, from before classes had an ID
      { path: "classes/:year/:semester/:section/:subject/*", element: <OldClassLink /> },
      { path: "section/add/*", element: <Navigate to="/classes/new" replace /> },
      { path: "section/edit/:year/:semester/:section/:subject", element: <OldClassLink tab="edit" /> },
      { path: "section/:year/:semester/:section/:subject", element: <OldClassLink tab="grades" /> },
      { path: "section/:year/:semester/:section/:subject/visualize_asmt", element: <OldClassLink tab="overview" /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
