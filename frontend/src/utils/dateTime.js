/**
 * Parse a timestamp string or Date safely.
 * Naive ISO/SQL datetime strings (without Z or offset) are treated as UTC
 * without manually adding any offset.
 */
export function parseUtcOrAwareDate(value) {
  if (!value) return null;
  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? null : value;
  }

  const raw = String(value).trim();
  if (!raw) return null;

  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(raw);
  let normalized = raw;
  if (!hasTimezone && /^\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?$/.test(raw)) {
    normalized = raw.includes(' ') ? raw.replace(' ', 'T') : raw;
    if (normalized.length === 10) {
      normalized = `${normalized}T00:00:00Z`;
    } else {
      normalized = `${normalized}Z`;
    }
  }

  const parsed = new Date(normalized);
  return Number.isNaN(parsed.getTime()) ? null : parsed;
}

/**
 * Format a UTC or timezone-aware timestamp into Indian Standard Time (Asia/Kolkata):
 * e.g., "08 Dec 2026, 09:30 AM IST"
 */
export function formatToIST(value) {
  const date = parseUtcOrAwareDate(value);
  if (!date) return 'Timestamp unavailable';

  const formatter = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Kolkata',
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });

  const parts = {};
  for (const part of formatter.formatToParts(date)) {
    if (part.type !== 'literal') {
      parts[part.type] = part.value;
    }
  }

  const dayPeriod = (parts.dayPeriod || '').toUpperCase();
  return `${parts.day} ${parts.month} ${parts.year}, ${parts.hour}:${parts.minute} ${dayPeriod} IST`;
}

/**
 * Format a research paper's publication date strictly from its API metadata.
 * Never fabricates missing month/day values and never falls back to upload dates.
 */
export function formatPublicationDate(publicationDate, publicationYear) {
  const raw = typeof publicationDate === 'string' ? publicationDate.trim() : '';

  if (raw) {
    // Full YYYY-MM-DD (or ISO timestamp starting with YYYY-MM-DD)
    const fullMatch = raw.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$/);
    if (fullMatch) {
      const year = Number(fullMatch[1]);
      const month = Number(fullMatch[2]);
      const day = Number(fullMatch[3]);
      if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
        const utcDate = new Date(Date.UTC(year, month - 1, day));
        if (!Number.isNaN(utcDate.getTime())) {
          return new Intl.DateTimeFormat('en-GB', {
            timeZone: 'UTC',
            day: 'numeric',
            month: 'long',
            year: 'numeric',
          }).format(utcDate);
        }
      }
    }

    // Year-Month YYYY-MM
    const ymMatch = raw.match(/^(\d{4})-(\d{2})$/);
    if (ymMatch) {
      const year = Number(ymMatch[1]);
      const month = Number(ymMatch[2]);
      if (month >= 1 && month <= 12) {
        const utcDate = new Date(Date.UTC(year, month - 1, 1));
        return new Intl.DateTimeFormat('en-GB', {
          timeZone: 'UTC',
          month: 'long',
          year: 'numeric',
        }).format(utcDate);
      }
    }

    // Year-only YYYY
    const yMatch = raw.match(/^(\d{4})$/);
    if (yMatch) {
      return yMatch[1];
    }
  }

  if (typeof publicationYear === 'number' && Number.isFinite(publicationYear) && publicationYear > 0) {
    return String(publicationYear);
  }
  if (typeof publicationYear === 'string' && /^\d{4}$/.test(publicationYear.trim())) {
    return publicationYear.trim();
  }

  return 'Publication date unavailable';
}

/**
 * Convert a paper's publication metadata into a comparable YYYYMMDD integer.
 * Returns null if no publication date or year is available.
 */
export function getPublicationSortValue(paper) {
  if (!paper) return null;
  const raw = typeof paper.publication_date === 'string' ? paper.publication_date.trim() : '';

  if (raw) {
    const fullMatch = raw.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$/);
    if (fullMatch) {
      return Number(fullMatch[1]) * 10000 + Number(fullMatch[2]) * 100 + Number(fullMatch[3]);
    }
    const ymMatch = raw.match(/^(\d{4})-(\d{2})$/);
    if (ymMatch) {
      return Number(ymMatch[1]) * 10000 + Number(ymMatch[2]) * 100;
    }
    const yMatch = raw.match(/^(\d{4})$/);
    if (yMatch) {
      return Number(yMatch[1]) * 10000;
    }
  }

  const yr = Number(paper.publication_year);
  if (Number.isFinite(yr) && yr >= 1000 && yr <= 9999) {
    return yr * 10000;
  }

  return null;
}

/**
 * Sort papers by publication date ('newest' or 'oldest') without mutating the input array.
 * Papers without publication dates always appear at the bottom in both directions.
 */
export function sortPapersByPublicationDate(papers, sortOrder = 'newest') {
  if (!Array.isArray(papers)) return [];

  const dated = [];
  const undated = [];

  for (const paper of papers) {
    const sortVal = getPublicationSortValue(paper);
    if (sortVal === null) {
      undated.push(paper);
    } else {
      dated.push({ paper, sortVal });
    }
  }

  dated.sort((a, b) =>
    sortOrder === 'oldest' ? a.sortVal - b.sortVal : b.sortVal - a.sortVal
  );

  return [...dated.map((entry) => entry.paper), ...undated];
}

/**
 * Return the inclusive [min, max] YYYYMMDD bounds for a paper's publication metadata,
 * or null if neither publication_date nor publication_year is available.
 */
export function getPublicationDateBounds(paper) {
  if (!paper) return null;
  const raw = typeof paper.publication_date === 'string' ? paper.publication_date.trim() : '';

  if (raw) {
    const fullMatch = raw.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T\s].*)?$/);
    if (fullMatch) {
      const y = Number(fullMatch[1]);
      const m = Number(fullMatch[2]);
      const d = Number(fullMatch[3]);
      if (m >= 1 && m <= 12 && d >= 1 && d <= 31) {
        const exact = y * 10000 + m * 100 + d;
        return { min: exact, max: exact };
      }
    }

    const ymMatch = raw.match(/^(\d{4})-(\d{2})$/);
    if (ymMatch) {
      const y = Number(ymMatch[1]);
      const m = Number(ymMatch[2]);
      if (m >= 1 && m <= 12) {
        return {
          min: y * 10000 + m * 100 + 1,
          max: y * 10000 + m * 100 + 31,
        };
      }
    }

    const yMatch = raw.match(/^(\d{4})$/);
    if (yMatch) {
      const y = Number(yMatch[1]);
      return { min: y * 10000 + 101, max: y * 10000 + 1231 };
    }
  }

  const yr = Number(paper.publication_year);
  if (Number.isFinite(yr) && yr >= 1000 && yr <= 9999) {
    return { min: yr * 10000 + 101, max: yr * 10000 + 1231 };
  }

  return null;
}

function parseInputDateInt(dateStr) {
  if (!dateStr || typeof dateStr !== 'string') return null;
  const match = dateStr.trim().match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!match) return null;
  return Number(match[1]) * 10000 + Number(match[2]) * 100 + Number(match[3]);
}

/**
 * Filter papers by publication date without mutating the input array.
 * preset: 'all' | '1y' | '3y' | '5y' | 'custom'
 * Papers without publication dates appear under 'all', and are excluded under date-specific filters.
 */
export function filterPapersByPublicationDate(
  papers,
  { preset = 'all', startDate = '', endDate = '', referenceDate = new Date() } = {}
) {
  if (!Array.isArray(papers)) return [];
  if (!preset || preset === 'all') return [...papers];

  if (preset === 'custom') {
    const startInt = parseInputDateInt(startDate);
    const endInt = parseInputDateInt(endDate);
    if (startInt === null && endInt === null) {
      return [...papers];
    }
    return papers.filter((paper) => {
      const bounds = getPublicationDateBounds(paper);
      if (!bounds) return false;
      if (startInt !== null && bounds.max < startInt) return false;
      if (endInt !== null && bounds.min > endInt) return false;
      return true;
    });
  }

  const yearsMap = { '1y': 1, '3y': 3, '5y': 5 };
  const yearsBack = yearsMap[preset];
  if (!yearsBack) return [...papers];

  const ref = referenceDate instanceof Date ? referenceDate : new Date(referenceDate);
  const cutoffDate = new Date(
    Date.UTC(ref.getUTCFullYear() - yearsBack, ref.getUTCMonth(), ref.getUTCDate())
  );
  const cutoffInt =
    cutoffDate.getUTCFullYear() * 10000 +
    (cutoffDate.getUTCMonth() + 1) * 100 +
    cutoffDate.getUTCDate();

  return papers.filter((paper) => {
    const bounds = getPublicationDateBounds(paper);
    if (!bounds) return false;
    return bounds.max >= cutoffInt;
  });
}
