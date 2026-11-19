import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trash2, Eye, CheckCircle, AlertCircle, Clock } from "lucide-react";
import { listDocuments, deleteDocument } from "../services/documentService";
import { openProtectedFile } from "../services/files";
import type { Document, VerificationStatus } from "../types";
import toast from "react-hot-toast";
import clsx from "clsx";

const STATUS_ICONS: Record<VerificationStatus, React.ReactNode> = {
  PENDING: <Clock size={14} className="text-gray-400" />,
  VERIFIED: <CheckCircle size={14} className="text-green-500" />,
  NEEDS_REVIEW: <AlertCircle size={14} className="text-yellow-500" />,
  REJECTED: <AlertCircle size={14} className="text-red-500" />,
};

const STATUS_COLORS: Record<VerificationStatus, string> = {
  PENDING: "bg-gray-100 text-gray-600",
  VERIFIED: "bg-green-100 text-green-700",
  NEEDS_REVIEW: "bg-yellow-100 text-yellow-700",
  REJECTED: "bg-red-100 text-red-700",
};

/**
 * Read-only list of the documents the user has shared. Documents are added inside the
 * assistant chat — this page only lets you view or delete them.
 */
export default function DocumentCenterPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    listDocuments()
      .then(setDocuments)
      .catch(() => toast.error("Couldn't load your documents"))
      .finally(() => setLoading(false));
  }, []);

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
        <h1 className="text-2xl font-bold text-gray-900">Your documents</h1>
        <p className="text-gray-500 mt-1">Documents you've shared with FormSathi</p>
      </div>

      <div className="card">
        {loading ? (
          <div className="py-12 text-center text-gray-400">Loading documents…</div>
        ) : documents.length === 0 ? (
          <div className="py-12 text-center text-gray-400">
            <p>No documents yet</p>
            <p className="text-sm mt-1">
              You'll attach documents inside the{" "}
              <Link to="/app/chat" className="text-brand-600 hover:underline">
                assistant chat
              </Link>{" "}
              when you apply.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {documents.map((doc) => (
              <div key={doc.id} className="flex items-center gap-4 p-4 rounded-xl border border-gray-100">
                <div className="flex-1 min-w-0">
                  <p className="font-medium text-gray-900 text-sm truncate">{doc.original_filename}</p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    {doc.document_type.replace(/_/g, " ")} · {new Date(doc.uploaded_at).toLocaleDateString()}
                  </p>
                </div>
                <span
                  className={clsx(
                    "badge flex items-center gap-1",
                    STATUS_COLORS[doc.verification_status] ?? "bg-gray-100 text-gray-600"
                  )}
                >
                  {STATUS_ICONS[doc.verification_status] ?? <Clock size={14} />}
                  {doc.verification_status.replace(/_/g, " ")}
                </span>
                <div className="flex items-center gap-2 flex-shrink-0">
                  {doc.download_url && (
                    <button
                      onClick={() => {
                        openProtectedFile(doc.download_url as string, "view").catch(() =>
                          toast.error("Could not open the document.")
                        );
                      }}
                      className="text-gray-400 hover:text-gray-600 transition-colors"
                      title="View document"
                    >
                      <Eye size={16} />
                    </button>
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
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
