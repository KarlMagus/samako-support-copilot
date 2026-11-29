import * as React from "react";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { cn } from "../../lib/utils";

export const Tabs = TabsPrimitive.Root;

export function TabsList({
  className,
  ...props
}: React.ComponentPropsWithoutRef<typeof TabsPrimitive.List>) {
  return (
    <TabsPrimitive.List
      className={cn(
        "grid w-full grid-cols-3 sm:inline-flex sm:w-auto items-center gap-1 rounded-xl border border-border bg-muted p-1",
        className
      )}
      {...props}
    />
  );
}

export function TabsTrigger({
  className,
  ...props
}: React.ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "inline-flex min-h-[40px] min-w-0 items-center justify-center gap-1.5 rounded-lg px-2 py-2 text-xs sm:px-3.5 sm:text-sm font-semibold text-muted-foreground transition-colors hover:text-foreground data-[state=active]:bg-card data-[state=active]:text-foreground data-[state=active]:shadow-xs data-[state=active]:border data-[state=active]:border-border cursor-pointer text-center leading-tight",
        className
      )}
      {...props}
    />
  );
}

export const TabsContent = TabsPrimitive.Content;
