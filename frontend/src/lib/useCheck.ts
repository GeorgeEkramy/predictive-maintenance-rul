/** Run a check: waiting, answer and failure; the to-do list is out of date afterwards. */
import { useMutation, useQueryClient } from "@tanstack/react-query";

export function useCheck<Input, Result>(run: (input: Input) => Promise<Result>) {
  const queries = useQueryClient();
  return useMutation({ mutationFn: run, onSuccess: () => queries.invalidateQueries({ queryKey: ["checks"] }) });
}
