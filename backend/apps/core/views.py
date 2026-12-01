import io
import os
from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse, HttpResponse
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend

from .models import PDFHistorique, GeneratedReport
from .serializers import DynamicModelSerializer, PDFHistoriqueSerializer, GeneratedReportSerializer
from apps.core.utils import StandardResponse
from .utils import process_pdf_async
# from .tasks import process_pdf_async


_STYLE_CELLULE = ParagraphStyle(
    'CelluleRapport', parent=getSampleStyleSheet()['Normal'], fontSize=7, leading=8.5,
)


def _cellule(texte):
    """Cellule de tableau avec retour à la ligne (un texte simple déborderait sur les colonnes voisines)."""
    return Paragraph(escape(str(texte or '')), _STYLE_CELLULE)


TABLE_STYLES = [
    TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]),
    TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
        ('BACKGROUND', (0, 1), (-1, -1), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]),
]


class GenericCRUDViewSet(viewsets.ModelViewSet):
    """
    ViewSet de base — toutes les vues héritent de celui-ci.
    Injecte automatiquement notifications et activités sur create/update.
    """
    model = None
    serializer_class = None
    queryset = None
    fields = '__all__'
    filter_backends = [DjangoFilterBackend]
    filterset_class = None

    def get_queryset(self):
        if self.queryset is not None:
            return self.queryset.all()
        if self.model is None:
            raise ValueError("'model' doit être défini dans la classe héritée.")
        return self.model.objects.all()

    def get_serializer_class(self):
        if self.serializer_class is not None:
            return self.serializer_class
        if self.model is None:
            raise ValueError("'model' doit être défini dans la classe héritée.")
        return DynamicModelSerializer.for_model(self.model, self.fields)

    def _get_model_name(self, instance=None):
        if self.model:
            return self.model.__name__
        if instance:
            return instance.__class__.__name__
        return "Objet"

    def _log(self, request, action_label, instance):
        """Enregistre une notification et une activité — seulement si authentifié."""
        if not request.user or not request.user.is_authenticated:
            return
        from apps.notifications.models import Notification
        model_name = self._get_model_name(instance)
        object_nom = getattr(instance, 'nom', None) or getattr(instance, 'name', str(instance))
        user = request.user

        Notification.creer(
            utilisateur=user,
            priorite=2,
            titre=f"{action_label} — {model_name}",
            data={
                "model_name": model_name,
                "objet_nom": object_nom,
                "notif": action_label,
            },
        )

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        return StandardResponse.render(
            data=response.data, 
            message="Liste des objets récupérée avec succès", 
            status_code=200
        )

    def retrieve(self, request, *args, **kwargs):
        response = super().retrieve(request, *args, **kwargs)
        return StandardResponse.render(
            data=response.data, message="Objet récupéré", status_code=200
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            obj = serializer.save()
            self._log(request, "Création", obj)
            return StandardResponse.render(
                data=serializer.data, message="Objet créé avec succès", status_code=201
            )
        return StandardResponse.render(
            data=serializer.errors,
            message="Données invalides",
            status_code=400
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        if serializer.is_valid():
            obj = serializer.save()
            self._log(request, "Modification", obj)
            return StandardResponse.render(
                data=serializer.data, message="Objet modifié avec succès", status_code=200
            )
        print(f"DEBUG: {self._get_model_name()} update errors: {serializer.errors}")
        return StandardResponse.render(
            data=serializer.errors,
            message="Données invalides",
            status_code=400
        )

class PDFHistoriqueViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PDFHistorique.objects.all()
    serializer_class = PDFHistoriqueSerializer
    permission_classes = [IsAuthenticated]


class GeneratedReportViewSet(GenericCRUDViewSet):
    model = GeneratedReport
    serializer_class = GeneratedReportSerializer
    queryset = GeneratedReport.objects.all()
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return self.queryset.filter(utilisateur=self.request.user)

    def perform_create(self, serializer):
        serializer.save(utilisateur=self.request.user)


class PDFGeneratorViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    def _advanced_pdf(self, data, infos=None, style_index=0):
        if infos is None:
            infos = {}
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            name='CustomCenter', parent=styles['Normal'],
            fontSize=13, alignment=TA_CENTER, textColor=colors.gray
        ))
        styles.add(ParagraphStyle(
            name='StyleTete', parent=styles['Normal'],
            fontSize=10, alignment=TA_LEFT, textColor=colors.black
        ))

        elements = [
            Paragraph("Rapports", styles['title']),
            Spacer(1, 0.2 * inch),
            Paragraph(infos.get('titre', 'Rapport'), styles['CustomCenter']),
            Spacer(1, 0.2 * inch),
        ]

        header_data = [
            [Paragraph("Predistock", styles['StyleTete'])],
            [Paragraph(date.today().strftime('%Y-%m-%d'), styles['StyleTete'])],
            [Paragraph(infos.get('sous_titre', ''), styles['StyleTete'])],
            [Paragraph(f"Auteur : {infos.get('auteur', 'Predistock')}", styles['StyleTete'])],
        ]
        header_table = Table(header_data, colWidths=[doc.width], hAlign='LEFT')
        header_table.setStyle(TableStyle([
            ('BOX', (0, 0), (-1, -1), 1, colors.black),
            ('BACKGROUND', (0, 0), (-1, 0), infos.get('couleur', colors.lightblue)),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements += [header_table, Spacer(1, 0.3 * inch)]

        col_widths = infos.get('colWidths')
        table = Table(data, colWidths=col_widths) if col_widths else Table(data)
        table.setStyle(TABLE_STYLES[style_index])
        elements.append(table)

        def _footer(canvas_obj, doc_obj):
            canvas_obj.saveState()
            canvas_obj.setFont("Helvetica", 9)
            canvas_obj.setFillColor(colors.grey)
            canvas_obj.drawCentredString(
                doc.leftMargin + doc.width / 2, 0.5 * inch,
                f"--Page {doc_obj.page}--"
            )
            canvas_obj.restoreState()

        doc.build(elements, onFirstPage=_footer, onLaterPages=_footer)
        buffer.seek(0)
        return buffer

    @action(detail=False, methods=['post'])
    def mouvements_stock(self, request):
        from apps.stock.models import MouvementStock
        # Historique complet : l'original ET son annulation y figurent, la colonne « Motif »
        # (ex. « Annulation de la livraison BC … ») permet de les distinguer.
        qs = MouvementStock.objects.select_related('produit', 'utilisateur').all()
        data = [["Produit", "Quantité", "Date", "Action", "Référence", "Motif", "Utilisateur"]] + [
            [
                _cellule(m.produit.name if m.produit else ''),
                m.quantity,
                m.date.strftime("%Y-%m-%d") if m.date else '',
                "entrée" if m.movement_type == 'IN' else "sortie",
                _cellule(m.referrence),
                _cellule(m.reason),
                _cellule(str(m.utilisateur) if m.utilisateur else ''),
            ]
            for m in qs
        ]
        infos = {
            "titre": "Mouvements de stock",
            "sous_titre": "Rapport des mouvements.",
            "auteur": request.user.username.upper(),
            "couleur": colors.lightgreen,
            "colWidths": [1.3*inch, 0.6*inch, 0.8*inch, 0.6*inch, 0.9*inch, 1.6*inch, 0.7*inch],
        }
        buffer = self._advanced_pdf(data, infos, style_index=1)
        PDFHistorique.objects.create(
            utilisateur=request.user,
            titre=f"mouvements_{date.today()}.pdf"
        )
        return FileResponse(buffer, as_attachment=True,
                            filename=f"mouvements_{date.today()}.pdf")

    @action(detail=False, methods=['post'])
    def dynamic(self, request):
        from apps.stock.models import MouvementStock, Inventaire, HistoriqueInventaire
        from apps.catalogue.models import Product
        
        table_type = request.data.get('table')
        spec = request.data.get('specific')

        if table_type == "MouvementStock":
            qs = MouvementStock.objects.all().order_by('-date', '-timestamp')
            if spec in ("IN", "OUT"):
                # Rapports « entrées » / « sorties » : flux RÉELS uniquement. L'annulation d'un achat
                # est une sortie de stock mais pas une vente (et celle d'une vente pas un achat) :
                # sans ce filtre, ces rapports listeraient des mouvements fantômes.
                qs = qs.effectifs().filter(movement_type=spec)
            # Sans filtre : historique complet, original ET annulation, distingués par le « Motif ».
            data = [["Produit", "Quantité", "Date", "Action", "Référence", "Motif", "Utilisateur", "Notes"]] + [
                [
                    _cellule(m.produit.name if m.produit else (m.produit_dv.designation if m.produit_dv else '')),
                    m.quantity,
                    m.date.strftime("%Y-%m-%d") if m.date else '',
                    "entrée" if m.movement_type == 'IN' else "sortie",
                    _cellule(m.referrence),
                    _cellule(m.reason),
                    _cellule(str(m.utilisateur) if m.utilisateur else ''),
                    _cellule(m.notes)
                ]
                for m in qs
            ]
            infos = {
                "titre": "Mouvements de stock détaillé",
                "sous_titre": f"Rapport des mouvements ({spec or 'Tous'}).",
                "auteur": request.user.username.upper(),
                "couleur": colors.lightgreen,
                "colWidths": [1.2*inch, 0.55*inch, 0.75*inch, 0.55*inch, 0.85*inch, 1.4*inch, 0.6*inch, 0.6*inch],
            }

        elif table_type == "Inventaire":
            qs = None
            if spec and str(spec).isdigit():
                qs = Inventaire.objects.filter(historique_id=spec).select_related('produit', 'produit__product')
            
            if not qs or not qs.exists():
                latest_histo = HistoriqueInventaire.objects.first()
                if latest_histo:
                    qs = Inventaire.objects.filter(historique=latest_histo).select_related('produit', 'produit__product')
                else:
                    qs = Inventaire.objects.none()

            data = [["ID", "Produit", "Désignation", "Théorique", "Physique", "Écart"]] + [
                [
                    inv.id,
                    str(inv.produit.product.name) if inv.produit and inv.produit.product else '',
                    inv.produit.designation if inv.produit else '',
                    inv.quantite_theo,
                    inv.quantite_phy,
                    (inv.quantite_phy or 0) - (inv.quantite_theo or 0), # Calcul sécurisé de l'écart
                ]
                for inv in qs
            ]
            infos = {
                "titre": "Inventaire physique des stocks",
                "sous_titre": "Rapport d'écarts d'inventaire.",
                "auteur": request.user.username.upper(),
                "couleur": colors.grey,
                "colWidths": [0.5*inch, 1.8*inch, 1.8*inch, 0.8*inch, 0.8*inch, 0.8*inch],
            }

        elif table_type == "Produits":
            qs = Product.objects.all().select_related('category').order_by('name')
            
            def get_stock_status_label(current, threshold):
                if current == 0: return "Rupture"
                if threshold <= 0: return "En stock"
                ratio = current / threshold
                if ratio <= 0.25: return "Critique"
                if ratio <= 0.50: return "Stock faible"
                return "En stock"

            data = [["Produit", "Catégorie", "Prix", "Quantité", "Statut"]] + [
                [
                    p.name, 
                    p.category.name if p.category else 'Non catégorisé',
                    p.price or 0,
                    p.current_stock,
                    get_stock_status_label(p.current_stock, p.stock_threshold)
                ]
                for p in qs
            ]
            infos = {
                "titre": "Catalogue des Produits",
                "sous_titre": "Exportation complète du catalogue.",
                "auteur": request.user.username.upper(),
                "couleur": colors.lightblue,
                "colWidths": [2.5*inch, 1.5*inch, 1*inch, 1*inch, 1.2*inch],
            }

        else: # Utilisateurs
            User = get_user_model()
            qs = User.objects.all().order_by('last_name', 'first_name')
            data = [["ID", "Nom Prénoms", "Email", "Téléphone", "Département", "Statut"]] + [
                [
                    u.id,
                    f"{u.last_name.upper()} {u.first_name}", 
                    u.email,
                    getattr(u, 'phone', '-'),
                    getattr(u, 'department', 'Predistock'),
                    "Actif" if u.is_active else "Inactif"
                ]
                for u in qs
            ]
            infos = {
                "titre": "Répertoire des Utilisateurs",
                "sous_titre": "Liste administrative du personnel.",
                "auteur": request.user.username.upper(),
                "couleur": colors.orangered,
                "colWidths": [0.5*inch, 1.8*inch, 1.8*inch, 1.2*inch, 1.2*inch, 0.7*inch],
            }

        export_format = request.data.get('format', 'pdf').lower()

        report_instance = None
        try:
            report_instance = GeneratedReport.objects.create(
                name=str(infos.get('titre', 'Rapport sans titre')).split('.')[0].replace('_', ' '),
                report_type=table_type or "Rapport personnalisé",
                format=export_format.upper(),
                size=f"{((len(data) if data else 0) * 0.5):.1f} KB",
                utilisateur=request.user if request.user.is_authenticated else None,
                status='Terminé'
            )
        except Exception as e:
            print(f"Erreur enregistrement historique: {e}")

        if export_format == 'csv':
            import csv
            import codecs
            from io import StringIO
            
            csv_buffer = StringIO()
            csv_buffer.write(codecs.BOM_UTF8.decode('utf-8'))
            writer = csv.writer(csv_buffer, delimiter=';', quotechar='"', quoting=csv.QUOTE_MINIMAL)
            for row in data:
                clean_row = [str(cell).replace('\n', ' ').strip() if cell is not None else '' for cell in row]
                writer.writerow(clean_row)
            
            content = csv_buffer.getvalue().encode('utf-8-sig')
            if report_instance:
                report_instance.file.save(f"{table_type or 'rapport'}_{date.today()}.csv", ContentFile(content), save=True)
            
            response = HttpResponse(content, content_type='text/csv; charset=utf-8-sig')
            response['Content-Disposition'] = f'attachment; filename="{table_type or "rapport"}.csv"'
            return response

        buffer = self._advanced_pdf(data, infos, style_index=1)
        if report_instance:
            report_instance.file.save(f"rapport_{date.today()}.pdf", ContentFile(buffer.getvalue()), save=True)
            
        return FileResponse(buffer, as_attachment=True, filename="rapport.pdf")

    @action(detail=False, methods=['post'], url_path='upload-pdf')
    def upload_pdf(self, request):
        file = request.FILES.get('pdf_file')
        historique_id = request.data.get('historique_id')
        if not file:
            return StandardResponse.render(message="Aucun fichier fourni.", status_code=400)
        if not file.name.lower().endswith('.pdf'):
            return StandardResponse.render(message="Le fichier doit être un PDF.", status_code=400)

        # 1. Sauvegarder le fichier temporairement pour l'OCR
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'pdf_uploads')
        os.makedirs(upload_dir, exist_ok=True)

        # Securing filename against path traversal
        safe_filename = os.path.basename(file.name)
        filename = f"inventaire_h{historique_id or 'unknown'}_{safe_filename}"
        
        # On utilise default_storage pour la persistance si besoin, 
        # mais ici on veut surtout le traiter immédiatement.
        path = default_storage.save(os.path.join('pdf_uploads', filename), file)
        abs_path = os.path.join(settings.MEDIA_ROOT, path)

        # 2. Lancer le traitement OCR en tâche de fond (thread) pour éviter les timeouts HTTP
        import threading
        thread = threading.Thread(
            target=process_pdf_async,
            kwargs={
                "file_path": abs_path,
                "historique_id": historique_id,
                "user_id": request.user.id,
            }
        )
        thread.start()

        return StandardResponse.render(
            data={
                "filename": filename, 
                "url": request.build_absolute_uri(settings.MEDIA_URL + path),
            },
            message="PDF uploadé. Le traitement OCR est en cours en arrière-plan. Les quantités se mettront à jour d'ici quelques instants.",
            status_code=202 # ACCEPTED
        )

    @action(detail=False, methods=['post'], url_path='process-pdf', url_name='process-pdf')
    def process_pdf_view(self, request):
        file          = request.FILES.get('pdf_file')
        historique_id = request.data.get('historique_id')

        if not file or not historique_id:
            return StandardResponse.render(
                message="pdf_file et historique_id sont requis.",
                status_code=400
            )
        if not file.name.lower().endswith('.pdf'):
            return StandardResponse.render(
                message="Le fichier doit être un PDF.",
                status_code=400
            )

        temp_dir  = os.path.join(settings.MEDIA_ROOT, 'temp_pdf')
        os.makedirs(temp_dir, exist_ok=True)

        safe_filename = os.path.basename(file.name)
        file_path = os.path.join(temp_dir, f"pdf_{historique_id}_{safe_filename}")

        with open(file_path, 'wb') as f:
            for chunk in file.chunks():
                f.write(chunk)

        result = process_pdf_async(
            file_path=file_path,
            historique_id=historique_id,
            user_id=request.user.id,
        )

        status_code = 200 if result.get('updated', 0) > 0 or result.get('detected', 0) == 0 else 206
        return StandardResponse.render(
            data=result,
            message=result.get('message', 'Traitement terminé.'),
            status_code=status_code
        )