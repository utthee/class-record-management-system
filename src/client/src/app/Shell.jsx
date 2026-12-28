import { Menu as MenuIcon } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useRef, useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";
import { toast, Toaster } from "sonner";
import { IconButton } from "../components/ui/Button";
import Logo from "../components/ui/Logo";
import { DELETED } from "../features/classes/restoreClass";
import { APP_NAME } from "../lib/app.js";
import Sidebar, { AccountMenu } from "./Sidebar";
import { UserAvatar } from "./UserAvatar";

export default function Shell() {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuButton = useRef(null);
  const { pathname } = useLocation();
  const before = useRef(pathname);

  // After a class is deleted, Home is shown with an Undo. It belongs to Home, so it goes when Home is left
  useEffect(() => {
    if (before.current === "/dashboard" && pathname !== "/dashboard") toast.dismiss(DELETED);
    before.current = pathname;
  }, [pathname]);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[17.5rem_minmax(0,1fr)]">
      <a href="#main" className="sr-only z-50 rounded-lg bg-sheet p-3 font-semibold focus:not-sr-only focus:fixed focus:top-2 focus:left-2">
        Skip to content
      </a>

      <aside className="sticky top-0 hidden h-dvh lg:block">
        <Sidebar />
      </aside>

      <header className="sticky top-0 z-30 flex h-16 items-center gap-1 border-b border-line bg-ground px-2 lg:hidden">
        <IconButton ref={menuButton} icon={MenuIcon} label="Main menu" aria-expanded={isMenuOpen} onClick={() => setIsMenuOpen(true)} />
        <Link to="/dashboard" className="mr-auto flex min-h-11 items-center gap-2 rounded-xl px-1 font-bold tracking-tight">
          <Logo size={30} />
          {APP_NAME}
        </Link>
        <AccountMenu>
          <button type="button" aria-label="Account menu" className="grid size-11 place-items-center rounded-full">
            <UserAvatar className="size-9 text-sm" />
          </button>
        </AccountMenu>
      </header>

      <Dialog.Root open={isMenuOpen} onOpenChange={setIsMenuOpen}>
        <Dialog.Portal>
          <Dialog.Overlay data-overlay="" className="fixed inset-0 z-40 bg-ink/50 lg:hidden" />
          <Dialog.Content
            aria-describedby={undefined}
            onCloseAutoFocus={(e) => {
              e.preventDefault();
              menuButton.current?.focus();
            }}
            className="fixed inset-y-0 left-0 z-40 w-[min(20rem,86vw)] rounded-r-3xl bg-ground shadow-2xl lg:hidden"
          >
            <Dialog.Title className="sr-only">Menu</Dialog.Title>
            <Sidebar onNavigate={() => setIsMenuOpen(false)} />
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>

      <main id="main" tabIndex={-1} className="min-w-0 outline-none lg:py-3 lg:pr-3">
        <div className="min-h-[calc(100dvh-4rem)] bg-sheet lg:min-h-[calc(100dvh-1.5rem)] lg:overflow-clip lg:rounded-3xl lg:border lg:border-line">
          <Outlet />
        </div>
      </main>
      <Toaster position="bottom-center" toastOptions={{ className: "font-sans! text-base! rounded-2xl!" }} />
    </div>
  );
}
