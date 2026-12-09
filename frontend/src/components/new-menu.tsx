import * as Menu from "@radix-ui/react-dropdown-menu";
import { BookOpen, CalendarClock, ListChecks, Plus, Timer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useFocus } from "@/components/focus";
import { useDialogs } from "@/components/forms";

const itemClass = "flex cursor-pointer select-none items-center gap-2 rounded-md px-2.5 py-2 text-sm outline-none data-[highlighted]:bg-muted [&_svg]:size-4 [&_svg]:text-muted-foreground";

export function NewMenu({ iconOnly = false, className }: { iconOnly?: boolean; className?: string }) {
  const { newTask, newSession, newSubject } = useDialogs();
  const { openQuickStart } = useFocus();
  return (
    <Menu.Root>
      <Menu.Trigger asChild>
        <Button size={iconOnly ? "icon" : "default"} className={className} aria-label="Create new">
          <Plus />{!iconOnly && "New"}
        </Button>
      </Menu.Trigger>
      <Menu.Portal>
        <Menu.Content align="start" sideOffset={6} className="z-50 min-w-48 rounded-lg border bg-card p-1 shadow-lg animate-fade-in">
          <Menu.Item className={itemClass} onSelect={() => newTask()}><ListChecks />New task</Menu.Item>
          <Menu.Item className={itemClass} onSelect={() => newSession()}><CalendarClock />Study session</Menu.Item>
          <Menu.Item className={itemClass} onSelect={() => newSubject()}><BookOpen />Subject</Menu.Item>
          <Menu.Separator className="my-1 h-px bg-border" />
          <Menu.Item className={itemClass} onSelect={() => openQuickStart()}><Timer />Start focus timer</Menu.Item>
        </Menu.Content>
      </Menu.Portal>
    </Menu.Root>
  );
}
