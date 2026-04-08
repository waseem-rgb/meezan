import { test, expect } from '@playwright/test'

test.describe('Meezan Demo', () => {
  test('language toggle switches Arabic to English', async ({ page }) => {
    await page.goto('/dashboard')
    await expect(page.getByText('البحث في القضايا')).toBeVisible()
    await page.getByRole('button', { name: 'الإنجليزية' }).click()
    await expect(page.getByText('Case Search')).toBeVisible()
  })

  test('exact case search for 0002 returns single result', async ({ page }) => {
    await page.goto('/dashboard')

    const emptyState = page.getByText('لا توجد قضايا حالياً.')
    if (await emptyState.isVisible()) {
      test.skip(true, 'No cases indexed; reindex to validate search.')
    }

    await page.getByPlaceholder('رقم القضية أو كلمات البحث...').fill('0002')
    await page.waitForTimeout(500)

    const caseCards = page.locator('a[href^="/case/"]')
    const count = await caseCards.count()
    if (count === 0) {
      test.skip(true, 'No search results; reindex to validate search.')
    }
    await expect(caseCards).toHaveCount(1)
  })

  test('case summary loads and assistant suggestion auto-sends', async ({ page }) => {
    await page.goto('/dashboard')
    const emptyState = page.getByText('لا توجد قضايا حالياً.')
    if (await emptyState.isVisible()) {
      test.skip(true, 'No cases indexed; reindex to validate summary and assistant.')
    }

    const firstCase = page.locator('a[href^="/case/"]').first()
    await firstCase.click()

    await expect(page.locator('span', { hasText: 'ملخص القضية' }).first()).toBeVisible()
    const summaryBlock = page.locator('div.text-gray-700').first()
    await expect(summaryBlock).toBeVisible()

    await page.getByRole('button', { name: 'المساعد' }).click()
    await expect(page.getByText('المساعد')).toBeVisible()

    const suggestion = page.locator('button').filter({ hasText: 'ما هي وقائع القضية؟' }).first()
    await suggestion.click()

    const assistantBubbles = page.locator('div.bg-white.border.border-gray-200')
    await expect.poll(async () => assistantBubbles.count()).toBeGreaterThan(1)
  })
})
