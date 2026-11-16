"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, Info, Loader2, Mail, Send } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useId, useState } from "react";
import { useForm } from "react-hook-form";
import { contactSchema, submitContact, type ContactInput, type ContactResult } from "@/lib/contact";
import { cn } from "@/lib/utils";

const field =
  "w-full rounded-xl border bg-background/50 px-3.5 text-sm text-foreground placeholder:text-foreground/35 transition-colors focus:outline-none focus:ring-2 focus:ring-accent/30";

/**
 * Contact form — React Hook Form + Zod.
 * States: idle → validating → submitting (spinner) → sent | error | not-connected.
 * With no endpoint configured it never claims to send; it offers a pre-filled
 * email instead (when an email address is configured).
 */
export function ContactForm({ endpoint, email }: { endpoint: string | null; email: string | null }) {
  const uid = useId();
  const [result, setResult] = useState<ContactResult | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    getValues,
    formState: { errors, isSubmitting },
  } = useForm<ContactInput>({
    resolver: zodResolver(contactSchema),
    mode: "onTouched",
    defaultValues: { name: "", email: "", subject: "", message: "" },
  });

  const onSubmit = async (data: ContactInput) => {
    setResult(null);
    const r = await submitContact(data, endpoint);
    setResult(r);
    if (r.status === "sent") reset();
  };

  const mailtoDraft = () => {
    if (!email) return null;
    const v = getValues();
    const body = `${v.message}\n\n— ${v.name} (${v.email})`;
    return `${email}?subject=${encodeURIComponent(v.subject)}&body=${encodeURIComponent(body)}`;
  };

  const id = (name: keyof ContactInput) => `${uid}-${name}`;
  const err = (name: keyof ContactInput) => errors[name]?.message;
  const describedBy = (name: keyof ContactInput) => (err(name) ? `${id(name)}-error` : undefined);

  const label = (name: keyof ContactInput, text: string) => (
    <label htmlFor={id(name)} className="mb-1.5 block font-mono text-[0.625rem] uppercase tracking-[0.14em] text-foreground-secondary">
      {text} <span aria-hidden className="text-accent-secondary">*</span>
    </label>
  );
  const error = (name: keyof ContactInput) =>
    err(name) ? (
      <p id={`${id(name)}-error`} role="alert" className="mt-1 text-xs text-danger">
        {err(name)}
      </p>
    ) : null;
  const tone = (name: keyof ContactInput) => (err(name) ? "border-danger/70" : "border-border focus:border-accent/60");

  return (
    <form noValidate onSubmit={handleSubmit(onSubmit)} className="flex h-full flex-col" aria-describedby={`${uid}-status`}>
      <div className="grid gap-3 sm:grid-cols-2 lg:gap-[clamp(0.5rem,1.4vh,0.875rem)]">
        <div>
          {label("name", "Name")}
          <input id={id("name")} autoComplete="name" aria-invalid={!!err("name")} aria-describedby={describedBy("name")} className={cn(field, "h-10", tone("name"))} {...register("name")} />
          {error("name")}
        </div>
        <div>
          {label("email", "Email")}
          <input id={id("email")} type="email" autoComplete="email" aria-invalid={!!err("email")} aria-describedby={describedBy("email")} className={cn(field, "h-10", tone("email"))} {...register("email")} />
          {error("email")}
        </div>
        <div className="sm:col-span-2">
          {label("subject", "Subject")}
          <input id={id("subject")} aria-invalid={!!err("subject")} aria-describedby={describedBy("subject")} className={cn(field, "h-10", tone("subject"))} {...register("subject")} />
          {error("subject")}
        </div>
        <div className="sm:col-span-2">
          {label("message", "Message")}
          <textarea
            id={id("message")}
            rows={4}
            aria-invalid={!!err("message")}
            aria-describedby={describedBy("message")}
            placeholder="A few lines about the opportunity, idea or problem…"
            className={cn(field, "block min-h-[6rem] resize-y py-2.5 lg:h-[clamp(5.5rem,16vh,9rem)]", tone("message"))}
            {...register("message")}
          />
          {error("message")}
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-3 lg:mt-[clamp(0.625rem,1.8vh,1rem)]">
        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex h-11 items-center gap-2 rounded-xl bg-gradient-to-r from-accent-tint to-accent-secondary px-5 text-[0.9375rem] font-semibold text-accent-foreground shadow-[0_8px_30px_-8px_color-mix(in_srgb,var(--accent)_70%,transparent)] transition-[filter] hover:brightness-110 disabled:cursor-wait disabled:opacity-70"
        >
          {isSubmitting ? <Loader2 aria-hidden className="size-4 animate-spin" /> : <Send aria-hidden className="size-4" />}
          {isSubmitting ? "Sending…" : "Send message"}
        </button>
        {!endpoint && !result && (
          <p className="flex items-center gap-1.5 text-xs text-foreground-secondary">
            <Info aria-hidden className="size-3.5 text-status-pending" />
            Form not connected yet — it will check your message but can’t send it.
          </p>
        )}
      </div>

      {/* Outcome */}
      <div id={`${uid}-status`} aria-live="polite">
        <AnimatePresence mode="wait" initial={false}>
          {result && (
            <motion.div
              key={result.status}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.25 }}
              className={cn(
                "mt-3 flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-[0.8125rem] leading-relaxed",
                result.status === "sent" && "border-status-active/40 bg-status-active/10 text-foreground",
                result.status === "error" && "border-danger/40 bg-danger/10 text-foreground",
                result.status === "not-connected" && "border-dashed border-status-pending/50 bg-status-pending/5 text-foreground/90",
              )}
            >
              {result.status === "sent" && (
                <>
                  <CheckCircle2 aria-hidden className="mt-0.5 size-4 shrink-0 text-status-active" />
                  <span>Message sent — thank you. I’ll reply to the address you gave.</span>
                </>
              )}
              {result.status === "error" && (
                <>
                  <AlertCircle aria-hidden className="mt-0.5 size-4 shrink-0 text-danger" />
                  <span>Not sent. {result.message}</span>
                </>
              )}
              {result.status === "not-connected" && (
                <>
                  <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-status-pending" />
                  <span>
                    <strong className="font-medium text-foreground">Your message was not sent.</strong> The form isn’t connected to a
                    mail service yet.{" "}
                    {email ? (
                      <a href={mailtoDraft() ?? email} className="inline-flex items-center gap-1 font-medium text-accent-secondary underline underline-offset-4">
                        <Mail aria-hidden className="size-3.5" /> Open it as an email instead
                      </a>
                    ) : (
                      <>Direct contact details will appear on this page once they’re added.</>
                    )}
                  </span>
                </>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </form>
  );
}
