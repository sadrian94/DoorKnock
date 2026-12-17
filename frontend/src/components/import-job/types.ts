export interface EditedJobMeta {
  title: string;
  company: string;
  company_url: string;
  location: string;
  workplace_type: string;
  salary_min: string | number;
  salary_max: string | number;
  salary_currency: string;
  salary_interval: string;
}

export interface DirectImportDraft {
  title: string;
  company: string;
  location: string;
  workplace: string;
}

export const EMPTY_EDITED_META: EditedJobMeta = {
  title: '',
  company: '',
  company_url: '',
  location: '',
  workplace_type: 'onsite',
  salary_min: '',
  salary_max: '',
  salary_currency: 'USD',
  salary_interval: 'year',
};

export const EMPTY_DIRECT_IMPORT_DRAFT: DirectImportDraft = {
  title: '',
  company: '',
  location: '',
  workplace: 'onsite',
};
