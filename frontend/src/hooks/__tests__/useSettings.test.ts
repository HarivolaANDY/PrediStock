import { describe, it, expect, beforeEach } from "vitest"
import { renderHook, act } from "@testing-library/react"
import { SettingsProvider, useSettings } from "../useSettings"

describe("useSettings — Dark Premium / Soft Light", () => {
  beforeEach(() => {
    localStorage.clear()
    document.documentElement.classList.remove("dark")
    document.body.className = ""
  })

  it("démarre en mode clair doux par défaut sans classe .dark", () => {
    const { result } = renderHook(() => useSettings(), { wrapper: SettingsProvider })
    expect(result.current.settings.darkMode).toBe(false)
    expect(document.documentElement.classList.contains("dark")).toBe(false)
  })

  it("bascule vers Dark Premium et applique la classe .dark et les variables sidebar", () => {
    const { result } = renderHook(() => useSettings(), { wrapper: SettingsProvider })

    act(() => {
      result.current.updateSettings({ darkMode: true, themeColor: "purple" })
    })

    expect(result.current.settings.darkMode).toBe(true)
    expect(document.documentElement.classList.contains("dark")).toBe(true)
    expect(document.body.classList.contains("purple")).toBe(true)
    expect(document.documentElement.style.getPropertyValue("--sidebar-background")).toBe("225 30% 9.5%")
  })

  it("revient en mode clair doux en conservant la couleur du thème", () => {
    const { result } = renderHook(() => useSettings(), { wrapper: SettingsProvider })

    act(() => {
      result.current.updateSettings({ darkMode: true, themeColor: "green" })
    })
    act(() => {
      result.current.updateSettings({ darkMode: false })
    })

    expect(document.documentElement.classList.contains("dark")).toBe(false)
    expect(document.documentElement.style.getPropertyValue("--sidebar-background")).toBe("160 72% 33%")
  })
})
