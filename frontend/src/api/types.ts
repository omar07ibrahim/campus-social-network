/** Response shapes of the backend API (see docs/openapi.json). */

export type Role = 'student' | 'moderator' | 'student_affairs'
export type MembershipRole = 'member' | 'officer'

export interface UserPublic {
  id: number
  display_name: string
  role: Role
}

export interface Membership {
  group_id: number
  group_name: string
  role: MembershipRole
}

export interface Me extends UserPublic {
  email: string
  memberships: Membership[]
}

export interface TokenResponse {
  access_token: string
  token_type: 'bearer'
  user: Me
}

export interface GroupRef {
  id: number
  name: string
  verified: boolean
}

export interface Group extends GroupRef {
  description: string
  member_count: number
  my_role: MembershipRole | null
}

export interface Member {
  user: UserPublic
  role: MembershipRole
}

export interface Post {
  id: number
  author: UserPublic
  group: GroupRef | null
  visibility: 'campus' | 'group'
  content_html: string
  status: 'published' | 'hidden'
  created_at: string
  comment_count: number
}

export interface Comment {
  id: number
  post_id: number
  author: UserPublic
  content: string
  created_at: string
}

export interface Draft {
  id: number
  group_id: number
  title: string
  content_html: string
  version: number
  editor: UserPublic
  published_post_id: number | null
  updated_at: string
}

export interface Report {
  id: number
  post_id: number
  reason: string
  created_at: string
}

export interface ModerationRecord {
  id: number
  post_id: number
  decided_by: number
  reason: string
  decided_at: string
  appeal_status: 'none' | 'pending' | 'restored' | 'upheld'
  appeal_statement: string | null
  appeal_decided_by: number | null
  appeal_note: string | null
}

export interface SummaryPoint {
  text: string
  source_comment_ids: number[]
}

export interface Summary {
  id: number
  post_id: number
  points: SummaryPoint[]
  comment_count: number
  model: string
  flag_count: number
  created_at: string
  label: string
}
