import { z } from "zod";

export const emailAddress = z.email("Enter a valid email address.");
export const amount = z
  .string()
  .regex(/^\d{1,16}(\.\d{1,2})?$/, "Enter a non-negative amount with up to two decimal places.");
export const currency = z.string().regex(/^[A-Z]{3}$/, "Enter a three-letter currency code.");
export const quantity = z
  .string()
  .regex(/^\d{1,14}(\.\d{1,4})?$/, "Enter a quantity with up to four decimal places.")
  .refine((value) => /[1-9]/.test(value), "Quantity must be greater than zero.");
export const reference = z.string().trim().min(1, "Enter a reference.").max(64);
export const role = z.enum(["viewer", "accountant", "finance_manager", "org_admin"]);
export const newPassword = z.string().min(12, "Enter at least 12 characters.").max(128);
export const loginPassword = z.string().min(1, "Enter your password.").max(128);

export function checked<T>(schema: z.ZodType<T>, value: unknown): T {
  const result = schema.safeParse(value);
  if (!result.success)
    throw new Error(result.error.issues[0]?.message ?? "Check the supplied values.");
  return result.data;
}
