import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import type { ComponentProps } from "react";
import { twMerge } from "tailwind-merge";
const variants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-bold transition-colors disabled:opacity-45 disabled:pointer-events-none focus-visible:outline-2",
  {
    variants: {
      variant: { default: "primary", secondary: "secondary", ghost: "ghost" },
      size: { default: "px-4 h-10", sm: "px-3 h-9" },
    },
    defaultVariants: { variant: "secondary", size: "default" },
  },
);
export function Button({
  className,
  variant,
  size,
  asChild,
  ...props
}: ComponentProps<"button"> &
  VariantProps<typeof variants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "button";
  return (
    <Comp
      className={twMerge(variants({ variant, size }), className)}
      {...props}
    />
  );
}
