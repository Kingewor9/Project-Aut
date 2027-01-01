import type { PlanId } from './subscription';

export interface User {
  id: string;
  telegram_id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  language_code: string;
  display_name: string;
  is_admin?: boolean;
  plan_tier?: PlanId;
  plan_expires_at?: string | null;
}
