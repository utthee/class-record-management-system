import { createBrowserRouter, Navigate } from "react-router-dom";
import AdminLayout from "../features/admin/AdminLayout";
import CatalogImportPage from "../features/admin/CatalogImportPage";
import CatalogReviewPage from "../features/admin/CatalogReviewPage";
import CourseOutcomesPage from "../features/admin/CourseOutcomesPage";
import CoursePage from "../features/admin/CoursePage";
import CoursesTab from "../features/admin/CoursesTab";
import DefaultScalePage from "../features/admin/DefaultScalePage";
import GeneralEducationPage from "../features/admin/GeneralEducationPage";
import LogTab from "../features/admin/LogTab";
import ProgramFormPage from "../features/admin/ProgramFormPage";
import ProgramPage from "../features/admin/ProgramPage";
import ProgramsTab from "../features/admin/ProgramsTab";
import SettingsTab from "../features/admin/SettingsTab";
import StudentImportPage from "../features/admin/StudentImportPage";
import StudentsTab from "../features/admin/StudentsTab";
import TeachersTab from "../features/admin/TeachersTab";
import CategoriesPage from "../features/classroom/CategoriesPage";
import DeletedClassesPage from "../features/classroom/DeletedClassesPage";
import ClassFormPage from "../features/classroom/ClassFormPage";
import ClassLayout from "../features/classroom/ClassLayout";
import ClassworkTab from "../features/classroom/ClassworkTab";
import OverviewTab from "../features/classroom/OverviewTab";
import PeopleTab from "../features/classroom/PeopleTab";
import GradesTab from "../features/grades/GradesTab";
import HomePage from "../features/home/HomePage";
import LoginPage from "../features/login/LoginPage";
import OutcomesTab from "../features/outcomes/OutcomesTab";
import ProfilePage from "../features/profile/ProfilePage";
import ClassScalePage from "../features/scale/ClassScalePage";
import ClassImportPage from "../features/students/ClassImportPage";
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
          { path: "log", element: <LogTab /> },
        ],
      },
      { path: "classes/deleted", element: <DeletedClassesPage /> },
      { path: "classes/new", element: <ClassFormPage /> },
      { path: "classes/:classId/edit", element: <ClassFormPage /> },
      { path: "classes/:classId/import", element: <ClassImportPage /> },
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
