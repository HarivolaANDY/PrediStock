import { useState, useEffect } from "react"
import { useSettings } from "@/hooks/useSettings"
import { Sun, Moon } from "lucide-react"
import { toast } from "sonner"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { 
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"


export default function Settings() {
  const { settings, updateSettings } = useSettings()

  const [systemName, setSystemName] = useState("")
  const [companyName, setCompanyName] = useState("")



  // ✅ Chargement des données réelles
  useEffect(() => {
    const headers = { "Authorization": `Token ${localStorage.getItem('token')}` }

    // Profil utilisateur
    fetch("http://localhost:8000/api/accounts/profile/", { headers })
      .then(res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })
      .then(data => {
        setCompanyName(data.company_name || "Predistock Inc.")
        setSystemName(data.system_name || "Predistock Analytics")
      })
      .catch(err => console.error("Erreur profil:", err))
  }, [])

  // ✅ Sauvegarde paramètres généraux
  const handleSaveGeneral = () => {
    fetch("http://localhost:8000/api/accounts/update-user/", {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Token ${localStorage.getItem('token')}`
      },
      body: JSON.stringify({
        company_name: companyName,
        system_name: systemName,
      })
    })
      .then(res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        return res.json()
      })
      .then(() => alert("Paramètres généraux sauvegardés !"))
      .catch(err => console.error("Erreur sauvegarde général:", err))
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Paramètre du Système</h1>
          <p className="text-muted-foreground">
            Configurer les préférences système et les paramètres globaux
          </p>
        </div>
      </div>

      {/* ===== CONTENU GÉNÉRAL ===== */}
      <div className="grid gap-6 lg:grid-cols-2 mt-6">
            <Card>
              <CardHeader>
                <CardTitle>Informations système</CardTitle>
                <CardDescription>
                  Configuration et informations de base du système
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <Label htmlFor="company-name">Nom de l'entreprise</Label>
                  {/* ✅ value + onChange au lieu de defaultValue */}
                  <Input
                    id="company-name"
                    value={companyName}
                    onChange={e => setCompanyName(e.target.value)}
                  />
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="system-name">Nom du système</Label>
                  {/* ✅ value + onChange au lieu de defaultValue */}
                  <Input
                    id="system-name"
                    value={systemName}
                    onChange={e => setSystemName(e.target.value)}
                  />
                </div>
                
                <div className="space-y-2">
                  <Label htmlFor="timezone">Fuseau horaire</Label>
                  <Select defaultValue="utc">
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="utc">UTC</SelectItem>
                      <SelectItem value="est">Eastern Time</SelectItem>
                      <SelectItem value="pst">Pacific Time</SelectItem>
                      <SelectItem value="cet">Central European Time</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                


                {/* ✅ Bouton général appelle handleSaveGeneral */}
                <Button
                  className="w-full text-white bg-bouton hover:bg-bouton-hover"
                  variant="outline"
                  onClick={handleSaveGeneral}
                >
                  Enregistrer les paramètres généraux
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Apparence</CardTitle>
                <CardDescription>
                  Personnaliser l'apparence de l'application
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-6">
                <div className="space-y-2">
                  <Label>Mode d'affichage</Label>
                  <div className="grid grid-cols-2 gap-3">
                    <Button
                      type="button"
                      variant={!settings.darkMode ? "default" : "outline"}
                      className="justify-start gap-2"
                      onClick={() => updateSettings({ darkMode: false })}
                    >
                      <Sun className="h-4 w-4" />
                      Clair (Doux)
                    </Button>
                    <Button
                      type="button"
                      variant={settings.darkMode ? "default" : "outline"}
                      className="justify-start gap-2"
                      onClick={() => updateSettings({ darkMode: true })}
                    >
                      <Moon className="h-4 w-4" />
                      Sombre (Premium)
                    </Button>
                  </div>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="theme-color">Couleur du thème</Label>
                  <Select
                    value={settings.themeColor || "blue"}
                    onValueChange={(value) => updateSettings({ themeColor: value })}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="blue">Bleue (Couleur par défaut)</SelectItem>
                      <SelectItem value="green">Vert</SelectItem>
                      <SelectItem value="purple">Violet</SelectItem>
                      <SelectItem value="orange">Orange</SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="space-y-2">
                  <Label htmlFor="date-format">Format de date</Label>
                  <Select
                    value={settings.dateFormat || "mdy"}
                    onValueChange={(value) => updateSettings({ dateFormat: value })}
                  >
                    <SelectTrigger>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="mdy">MM/DD/YYYY</SelectItem>
                      <SelectItem value="dmy">DD/MM/YYYY</SelectItem>
                      <SelectItem value="ymd">YYYY-MM-DD</SelectItem>
                    </SelectContent>
                  </Select>
                </div>


                <Button
                  className="w-full text-white bg-bouton hover:bg-bouton-hover"
                  variant="outline"
                  onClick={() => toast.success("Paramètres d'apparence enregistrés")}
                >
                  Enregistrer les paramètres d'apparence
                </Button>
              </CardContent>
            </Card>
          </div>
    </div>
  )
}