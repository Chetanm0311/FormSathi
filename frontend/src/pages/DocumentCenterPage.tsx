import { useCallback, useEffect, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Upload, Trash2, Eye, RefreshCw, CheckCircle, AlertCircle, Clock } from "lucide-react";
import { listDocuments, uploadDocument, extractDocument, deleteDocument } from "../services/documentService";
import type { Document } from "../types";
import toast from "react-hot-toast";
import clsx from "clsx";

const DOC_TYPES = [
  "AADHAAR",
  "PAN_CARD",
  "VOTER_ID",
  "RATION_CARD",
  "INCOME_PROOF",
  "CASTE_CERTIFICATE",
  "SCHOOL_LEAVING_CERT",
  "ELECTRICITY_BILL",
  "DRIVING_LICENSE",
  "PASSPORT",
  "OTHER",
];

const STATUS_ICONS = {
  PENDING: <Clock size={14} className="text-gray-400" />,
  VERIFIED: <CheckCircle size={14} className="text-green-500" />,
  NEEDS_REVIEW: <AlertCircle size={14} className="text-yellow-500" />,
  REJECTED: <AlertCircle size={14} className="text-red-500" />,
};

const STATUS_COLORS = {
  PENDING: "bg-gray-100 text-gray-600",
  VERIFIED: "bg-green-100 text-green-700",
  NEEDS_REVIEW: "bg-yellow-100 text-yellow-700",
  REJECTED: "bg-red-100 text-red-700",
};

export default function DocumentCenterPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [selectedType, setSelectedType] = useState("AADHAAR");
  const [extracting, setExtracting] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const docs = await listDocuments();
      setDocuments(docs);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const onDrop = useCallback(
    async (files: File[]) => {
      if (!files[0]) return;
      setUploading(true);
      try {
        await uploadDocument(files[0], selectedType);
        toast.success("Document uploaded successfully");
        load();
      } catch {
        toast.error("Upload failed. Please check file type (PDF, JPG, PNG).");
      } finally {
        setUploading(false);
      }
    },
    [selectedType]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { "image/*": [".jpg", ".jpeg", ".png"], "application/pdf": [".pdf"] },
    maxFiles: 1,
  });

  const handleExtract = async (docId: string) => {
    setExtracting(docId);
    try {
      await extractDocument(docId);
      toast.success("Text extracted successfully");
      load();
    } catch {
      toast.error("Extraction failed");
    } finally {
      setExtracting(null);
    }
  };

  const handleDelete = async (docId: string) => {
    if (!confirm("Delete this document?")) return;
    try {
      await deleteDocument(docId);
      toast.success("Document deleted");
      setDocuments((d) => d.filter((doc) => doc.id !== docId));
    } catch {
      toast.error("Delete failed");
    }
  };

  return (
    <div className="p-8 max-w-5xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-gray-900">Document Center</h1>
        <p className="text-gray-500 mt-1">Upload and manage your government documents</p>
      </div>

      {/* Upload section */}
      <div className="card mb-8">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Upload Document</h2>
        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-1">Document Type</label>
          <select
            value={selectedType}
            onChange={(e) => setSelectedType(e.target.value)}
            className="input max-w-xs"
          >
            {DOC_TYPES.map((t) => (
              <option key={t} value={t}>
                {t.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </div>

        <div
          {...getRootProps()}
          className={clsx(
            "border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors",
            isDragActive
              ? "border-brand-500 bg-brand-50"
              : "border-gray-200 hover:border-gray-300 hover:bg-gray-50"
          )}
        >
          <input {...getInputProps()} />
          <Upload size={32} className="mx-auto text-gray-300 mb-3" />
          {uploading ? (
            <p className="text-gray-600">Uploading…</p>
          ) : isDragActive ? (
            <p className="text-brand-600 font-medium">Drop file here</p>
          ) : (
            <>
              <p className="text-gray-600 font-medium">Drop file here or click to browse</p>
              <p className="text-gray-400 text-sm mt-1">PDF, JPG, PNG up to 10MB</p>
            </>
          )}
        </div>
      </div>

      {/* Documents list */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900">Your Documents</h2>
          <button
            onClick={load}
            className="text-gray-400 hover:text-gray-600 transition-colors"
            title="Refresh"
          >
            <RefreshCw size={18} />
          </button>
        </div>

        {loading ? (
          <div className="py-12 text-center text-gray-400">Loading documents…</div>
        ) : documents.length === 0 ? (
          <div className="py-12 text-center text-gray-400">
            <p>No documents uploaded yet</p>
            <p className="text-sm mt-1">Upload your first document above</p>
          </div>
        ) : (
          <div className="space-y-3">
            {documents.map((doc) => {
              const statusColor = STATUS_COLORS[doc.verification_status] || "bg-gray-100 text-gray-600";
              const statusIcon = STATUS_ICONS[doc.verification_status] || <Clock size={14} />;
              return (
                <div
                  key={doc.id}
                  className="flex items-center gap-4 p-4 rounded-xl border border-gray-100"
                >
                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-gray-900 text-sm truncate">
                      {doc.original_filename}
                    </p>
                    <p className="text-xs text-gray-500 mt-0.5">
                      {doc.document_type.replace(/_/g, " ")} ·{" "}
                      {new Date(doc.uploaded_at).toLocaleDateString()}
                    </p>
                    {doc.extraction_confidence !== undefined && (
                      <p className="text-xs text-gray-400 mt-0.5">
                        OCR confidence: {(doc.extraction_confidence * 100).toFixed(0)}%
                      </p>
                    )}
                  </div>
                  <span className={clsx("badge flex items-center gap-1", statusColor)}>
                    {statusIcon}
                    {doc.verification_status.replace(/_/g, " ")}
                  </span>
                  <div className="flex items-center gap-2 flex-shrink-0">
                    <button
                      onClick={() => handleExtract(doc.id)}
                      disabled={extracting === doc.id}
                      className="text-xs text-brand-600 hover:text-brand-800 font-medium disabled:opacity-50"
                      title="Extract text with OCR"
                    >
                      {extracting === doc.id ? "Extracting…" : "Extract"}
                    </button>
                    {doc.download_url && (
                      <a
                        href={doc.download_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-gray-400 hover:text-gray-600 transition-colors"
                        title="View document"
                      >
                        <Eye size={16} />
                      </a>
                    )}
                    <button
                      onClick={() => handleDelete(doc.id)}
                      className="text-gray-400 hover:text-red-500 transition-colors"
                      title="Delete document"
                    >
                      <Trash2 size={16} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
