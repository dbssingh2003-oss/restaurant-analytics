export interface Restaurant {
  restaurant_id: string;
  restaurant_name: string;
  owner_email: string;
  is_active: boolean;
  created_at: string;
}

export interface LoginRequest {
  owner_email: string;
  password: string;
}

export interface RegisterRequest {
  restaurant_name: string;
  owner_email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  restaurant: Restaurant;
}