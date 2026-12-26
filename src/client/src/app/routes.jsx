import { createBrowserRouter, Navigate } from "react-router-dom";
import AdminLayout from "../features/admin/AdminLayout";
import LogTab from "../features/admin/LogTab";
import ProgramFormPage from "../features/admin/ProgramFormPage";
import ProgramPage from "../features/admin/ProgramPage";
import ProgramsTab from "../features/admin/ProgramsTab";
import SharedStudentsTab from "../features/admin/SharedStudentsTab";
import TeachersTab from "../features/admin/TeachersTab";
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
      // A program could have the code NEW, so this address only matches in small letters
      { path: "admin/programs/new", element: <ProgramFormPage key="new" />, caseSensitive: true },
      { path: "admin/programs/:code/setup", element: <ProgramFormPage key="setup" /> },
      {
        path: "admin",
        element: <AdminLayout />,
        children: [
          { index: true, element: <Navigate to="teachers" replace /> },
          { path: "teachers", element: <TeachersTab /> },
          { path: "students", element: <SharedStudentsTab /> },
          { path: "programs", element: <ProgramsTab /> },
          { path: "programs/:code", element: <ProgramPage /> },
          { path: "log", element: <LogTab /> },
        ],
      },
      { path: "classes/deleted", element: <DeletedClassesPage /> },
      { path: "classes/new", element: <ClassFormPage /> },
      { path: "classes/:year/:semester/:section/:subject/edit", element: <ClassFormPage /> },
      {
        path: "classes/:year/:semester/:section/:subject",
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
      { path: "section/add/*", element: <Navigate to="/classes/new" replace /> },
      { path: "section/edit/:year/:semester/:section/:subject", element: <OldClassLink tab="edit" /> },
      { path: "section/:year/:semester/:section/:subject", element: <OldClassLink tab="grades" /> },
      { path: "section/:year/:semester/:section/:subject/visualize_asmt", element: <OldClassLink tab="overview" /> },
      { path: "*", element: <NotFoundPage /> },
    ],
  },
]);
