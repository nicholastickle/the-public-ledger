import type { MetadataRoute } from 'next';

// Public site URL. Set NEXT_PUBLIC_SITE_URL once a custom domain is owned and connected.
const SITE_URL =
  process.env.NEXT_PUBLIC_SITE_URL ?? 'https://the-public-ledger-omega.vercel.app';

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    {
      url: SITE_URL,
      lastModified: new Date(),
      changeFrequency: 'daily',
      priority: 1,
    },
  ];
}
