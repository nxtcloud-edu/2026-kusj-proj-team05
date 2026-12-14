export interface Politician {
  id: string;
  name: string;
  party: string;
  district: string;
  photo: string;
}

export interface SearchPoliticians {
  q?: string;
}
