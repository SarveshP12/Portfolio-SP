import { z } from "zod";

/** Contact form schema — shared by the client form and any future API route. */
export const contactSchema = z.object({
  name: z.string().trim().min(2, "Please enter your name.").max(80, "That name is a little long."),
  email: z.string().trim().min(1, "Please enter your email.").pipe(z.email("Please enter a valid email address.")),
  subject: z.string().trim().min(3, "Please add a short subject.").max(120, "Keep the subject under 120 characters."),
  message: z
    .string()
    .trim()
    .min(20, "Please write at least 20 characters.")
    .max(4000, "Please keep the message under 4,000 characters."),
});

export type ContactInput = z.infer<typeof contactSchema>;

export type ContactResult =
  | { status: "sent" }
  | { status: "not-connected" }
  | { status: "error"; message: string };

/**
 * Submission handler.
 *
 * PLACEHOLDER BEHAVIOUR (no backend yet): when `endpoint` is null this
 * returns `not-connected` immediately — it never simulates a send and never
 * reports success. The UI then says plainly that nothing was sent.
 *
 * FUTURE: set NEXT_PUBLIC_CONTACT_ENDPOINT (see data/contact.ts). The data is
 * POSTed as JSON; any 2xx response counts as sent, anything else as an error.
 */
export async function submitContact(data: ContactInput, endpoint: string | null): Promise<ContactResult> {
  if (!endpoint) return { status: "not-connected" };

  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(data),
    });
    if (res.ok) return { status: "sent" };
    return { status: "error", message: `The server responded with ${res.status}. Please try again or use another channel.` };
  } catch {
    return { status: "error", message: "Couldn’t reach the server. Check your connection and try again." };
  }
}
