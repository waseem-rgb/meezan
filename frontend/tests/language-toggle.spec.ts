import { test, expect } from '@playwright/test'

test('language toggle enforces full language mode', async ({ page }) => {
  await page.goto('/login')

  await expect(page.locator('text=نظام ميزان')).toBeVisible()
  await expect(page.locator('text=النظام القضائي الذكي')).toBeVisible()

  await page.getByRole('button', { name: 'الإنجليزية' }).click()

  await expect(page.locator('text=Meezan System')).toBeVisible()
  await expect(page.locator('text=Judicial Assistant System')).toBeVisible()

  const dirEn = await page.evaluate(() => document.documentElement.dir)
  await expect(dirEn).toBe('ltr')

  await page.getByRole('button', { name: 'Arabic' }).click()

  await expect(page.locator('text=نظام ميزان')).toBeVisible()
  const dirAr = await page.evaluate(() => document.documentElement.dir)
  await expect(dirAr).toBe('rtl')
})
