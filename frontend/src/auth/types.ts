export type UserRole = 'PARTICIPANT' | 'ORGANIZER' | 'JUDGE' | 'ADMIN'
export type Session = { id: string; role: UserRole; name: string }
export type LegalPage = 'privacy' | 'terms'

export const portalPathForRole = (role: UserRole): string => ({
  PARTICIPANT: '/student/login',
  ORGANIZER: '/host/login',
  JUDGE: '/judge/login',
  ADMIN: '/admin/login',
})[role]

export const roleLabel = (role: UserRole): string => ({
  PARTICIPANT: 'Student',
  ORGANIZER: 'Host Admin',
  JUDGE: 'Judge',
  ADMIN: 'Super Admin',
})[role]
