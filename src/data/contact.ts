/**
 * Contact section content.
 *
 * - Email / LinkedIn / GitHub / CV come from `data/profile.ts` — set them there.
 * - Availability is set by hand. `null` = not stated, and nothing is shown as
 *   "open". Never infer availability.
 * - The form posts to `formEndpoint` (see lib/contact.ts). While it is `null`
 *   the form validates but clearly says it cannot send.
 */

export const contactSection = {
  eyebrow: "Start a Conversation",
  heading: { lead: "Have Something Interesting", highlight: "in Mind?" },
  supportingText:
    "Whether it’s an opportunity, a technical collaboration or an interesting problem to solve, I’d be glad to connect.",
};

export type AvailabilityId = "opportunities" | "collaborations" | "discussions";

export const availability: { id: AvailabilityId; label: string; open: boolean | null }[] = [
  { id: "opportunities", label: "Open to opportunities", open: true },
  { id: "collaborations", label: "Open to collaborations", open: true },
  { id: "discussions", label: "Available for technical discussions", open: true },
];

/**
 * Where the contact form sends JSON `{ name, email, subject, message }`.
 * Set NEXT_PUBLIC_CONTACT_ENDPOINT (e.g. a Formspree URL or your own API
 * route) to enable sending. `null` → form runs in "not connected" mode.
 */
export const formEndpoint: string | null = process.env.NEXT_PUBLIC_CONTACT_ENDPOINT || null;
