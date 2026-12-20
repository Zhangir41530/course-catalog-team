"use client";

import { useActionState } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { SubmitButton } from "@/components/SubmitButton";
import { register } from "@/app/register/actions";

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} role="alert" className="text-sm text-destructive">
      {message}
    </p>
  );
}

export function RegisterForm({ next }: { next: string }) {
  const [state, action] = useActionState(register, undefined);
  const f = state?.fields ?? {};
  return (
    <form action={action} className="flex flex-col gap-4">
      <input type="hidden" name="next" value={next} />
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="name">Your name</Label>
        <Input
          id="name"
          name="name"
          autoComplete="name"
          required
          minLength={2}
          maxLength={100}
          defaultValue={state?.values.name}
          aria-invalid={Boolean(f.name)}
          aria-describedby={f.name ? "name-error" : undefined}
        />
        <FieldError id="name-error" message={f.name} />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="email">E-mail</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          required
          defaultValue={state?.values.email}
          aria-invalid={Boolean(f.email)}
          aria-describedby={f.email ? "email-error" : undefined}
        />
        <FieldError id="email-error" message={f.email} />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={15}
          maxLength={128}
          aria-invalid={Boolean(f.password)}
          aria-describedby={f.password ? "password-error" : "password-hint"}
        />
        <p id="password-hint" className="text-xs text-muted-foreground">
          15 to 128 characters. A short phrase of several words is easy to remember.
        </p>
        <FieldError id="password-error" message={f.password} />
      </div>
      {state?.error && (
        <p role="alert" className="text-sm text-destructive">
          {state.error}
        </p>
      )}
      <SubmitButton pendingText="Creating your account…">Create account</SubmitButton>
    </form>
  );
}
