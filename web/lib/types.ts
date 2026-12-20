export type Level = "beginner" | "intermediate" | "advanced";
export type CourseSort = "popular" | "title";

export type Course = {
  id: string;
  title: string;
  description: string;
  credits: number;
  level: Level;
  isElective: boolean;
  likes: number;
  enrolledCount: number;
  lessonsCount: number;
  durationSeconds: number;
};

export type CourseStats = {
  totalCourses: number;
  electives: number;
  byLevel: Record<Level, number>;
  totalLikes: number;
  totalEnrollments: number;
};

export type CurrentUser = {
  id: number;
  email: string;
  role: "student" | "admin";
  studentId: number | null;
  name: string | null;
};

export type EnrollmentWithCourse = {
  id: number;
  studentId: number;
  courseId: string;
  createdAt: string;
  course: Course;
};

/** RFC 9457 Problem Details, as the API sends them. */
export type Problem = {
  type: string;
  title: string;
  status: number;
  detail: string;
  errors?: { field: string; message: string }[];
};

export const LEVELS: Level[] = ["beginner", "intermediate", "advanced"];

export const LEVEL_LABEL: Record<Level, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export type LessonPublic = {
  id: number;
  position: number;
  title: string;
  durationSeconds: number;
  isPreview: boolean;
};

export type LessonAdmin = LessonPublic & {
  courseId: string;
  description: string;
  hasVideo: boolean;
  videoType: "mp4" | "webm" | null;
  videoSize: number | null;
};

/** "1 h 05 min", "12 min", "45 s" */
export function formatDuration(totalSeconds: number): string {
  if (totalSeconds < 60) return `${totalSeconds} s`;
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.round((totalSeconds % 3600) / 60);
  return hours ? `${hours} h ${String(minutes).padStart(2, "0")} min` : `${minutes} min`;
}

/** "3:05" for a lesson */
export function formatClock(totalSeconds: number): string {
  const m = Math.floor(totalSeconds / 60);
  const s = totalSeconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export type LessonDetail = LessonPublic & {
  courseId: string;
  description: string;
  hasVideo: boolean;
  /** where this student stopped (extra feature "Resume") */
  positionSeconds?: number | null;
};

export type CourseProgress = {
  completedLessonIds: number[];
  completedLessons: number;
  totalLessons: number;
  percent: number;
  nextLessonId: number | null;
};
