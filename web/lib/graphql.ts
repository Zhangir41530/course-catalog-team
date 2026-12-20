import "server-only";
import { apiBase } from "@/lib/config";

export type GraphQLError = { message: string; path?: (string | number)[]; extensions?: { code?: string } };

export class GraphQLRequestError extends Error {
  constructor(public errors: GraphQLError[]) {
    super(errors.map((e) => e.message).join("; "));
    this.name = "GraphQLRequestError";
  }
  get unauthenticated() {
    return this.errors.some((e) => e.extensions?.code === "UNAUTHENTICATED");
  }
}

export async function gql<T>(query: string, variables: Record<string, unknown>, token?: string): Promise<T> {
  const res = await fetch(`${apiBase()}/graphql`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ query, variables }),
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`The service answered ${res.status}`);
  const body: { data: T | null; errors?: GraphQLError[] } = await res.json();
  if (body.errors?.length) throw new GraphQLRequestError(body.errors);
  return body.data as T;
}
