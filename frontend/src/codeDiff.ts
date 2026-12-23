export { parseDiff } from "./diff"
export type { DiffLine, DiffFile as FileChange } from "./diff"
import { parseDiff } from "./diff"

export const allFilesReviewed = (diff: string, reviewed: string[] = []) => {
  const files = parseDiff(diff)
  return files.length > 0 && files.every((file) => reviewed.includes(file.path))
}
