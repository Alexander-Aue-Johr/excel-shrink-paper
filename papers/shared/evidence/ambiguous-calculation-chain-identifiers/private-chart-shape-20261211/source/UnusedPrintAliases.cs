using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml;

/// <summary>Qualify and rename unused reserved-name aliases in disposable copies.
/// Printing builtins and all expressions remain intact. This is not a visual verdict.</summary>
public static class UnusedPrintAliases
{
    private const string SpreadsheetNamespace = "http://schemas.openxmlformats.org/spreadsheetml/2006/main";
    private const string ContentTypeNamespace = "http://schemas.openxmlformats.org/package/2006/content-types";
    private const string RelationshipNamespace = "http://schemas.openxmlformats.org/package/2006/relationships";
    private const string PrinterContentType = "application/vnd.openxmlformats-officedocument.spreadsheetml.printerSettings";
    private const string PropertiesNamespace = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties";
    private const string PropertyTypesNamespace = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes";
    private const long PartBudgetBytes = 8 * 1024 * 1024;
    private const long PackageBudgetBytes = 16 * 1024 * 1024;

    private static readonly Regex ConstantFormula = new Regex(
        @"\A[0-9]+(?:\.[0-9]+)?(?:\*[0-9]+(?:\.[0-9]+)?)*\z", RegexOptions.CultureInvariant);
    private static readonly Regex EncodedCharacter = new Regex(
        @"_x[0-9a-f]{4}_", RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex LocalReference = new Regex(
        @"\G(?:'(?<quoted>(?:[^']|'')+)'|(?<plain>[^'!\[\],\r\n]+))!(?<area>#REF!|\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}(?::\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6})?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3}|\$?[1-9][0-9]{0,6}:\$?[1-9][0-9]{0,6})(?<separator>,|$)",
        RegexOptions.CultureInvariant);

    public sealed class Rename
    {
        public string OriginalName;
        public int LocalSheetIndex;
        public string Replacement;
        public string ExpressionSha256;
    }

    public sealed class Preparation
    {
        public string Status = "not_applicable";
        public string Reason = "no_plain_reserved_alias";
        public int InspectedXmlParts;
        public long InspectedXmlBytes;
        public int ConstantFormulas;
        public string SourceSha256;
        public string PreparedSha256;
        public readonly List<Rename> Renames = new List<Rename>();
    }

    private sealed class Plan
    {
        public XmlDocument Workbook;
        public List<XmlElement> Aliases = new List<XmlElement>();
        public List<string> SheetNames = new List<string>();
        public HashSet<string> DefinedNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        public List<Rename> Renames = new List<Rename>();
    }

    public static Preparation Prepare(string workbook)
    {
        var result = new Preparation();
        var pending = workbook + ".unused-aliases-prepared";
        var ownsPending = false;
        try
        {
            using (var source = ZipFile.OpenRead(workbook))
            {
                var plan = Inspect(source, result);
                if (plan == null) return result;
                result.SourceSha256 = FileSha256(workbook);
                ApplyRenames(plan);
                using (var file = new FileStream(pending, FileMode.CreateNew))
                {
                    ownsPending = true;
                    WriteCopy(source, file, plan.Workbook);
                }
                result.Renames.AddRange(plan.Renames);
            }
            File.Replace(pending, workbook, null);
            result.PreparedSha256 = FileSha256(workbook);
            result.Status = "renamed_unused_aliases";
            result.Reason = "closed_constant_formula_package";
            return result;
        }
        finally
        {
            if (ownsPending && File.Exists(pending)) File.Delete(pending);
        }
    }

    private static Plan Inspect(ZipArchive source, Preparation result)
    {
        var entry = source.GetEntry("xl/workbook.xml");
        if (entry == null) return Reject(result, "workbook_missing");
        var workbook = ReadXml(entry, result);
        if (workbook == null) return null;
        var root = workbook.DocumentElement;
        if (root == null || root.LocalName != "workbook" || root.NamespaceURI != SpreadsheetNamespace)
            return Reject(result, "unsupported_workbook_namespace");
        var plan = new Plan { Workbook = workbook };
        var namespaces = new XmlNamespaceManager(workbook.NameTable);
        namespaces.AddNamespace("s", SpreadsheetNamespace);
        foreach (XmlElement sheet in root.SelectNodes("s:sheets/s:sheet", namespaces))
            plan.SheetNames.Add(sheet.GetAttribute("name"));
        foreach (XmlElement name in root.SelectNodes("s:definedNames/s:definedName", namespaces))
        {
            plan.DefinedNames.Add(name.GetAttribute("name"));
            if (IsAlias(name.GetAttribute("name"))) plan.Aliases.Add(name);
        }
        if (plan.Aliases.Count == 0) return null;
        var uniqueSheets = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var sheet in plan.SheetNames)
            if (sheet.Length == 0 || !uniqueSheets.Add(sheet)) return Reject(result, "ambiguous_sheet_names");
        if (!InspectPackage(source, plan, result)) return null;
        if (!PlanRenames(plan, result)) return null;
        return plan;
    }

    private static bool InspectPackage(ZipArchive source, Plan plan, Preparation result)
    {
        if (source.Entries.Count > 4096) return RejectPackage(result, "inspection_budget_exceeded");
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var contentTypes = ReadContentTypes(source, result);
        if (contentTypes == null) return false;
        foreach (var entry in source.Entries)
        {
            var name = entry.FullName;
            if (!paths.Add(name) || name.Contains("\\") || name.StartsWith("/", StringComparison.Ordinal) ||
                Array.IndexOf(name.Split('/'), "..") >= 0)
                return RejectPackage(result, "ambiguous_package_path");
            if (IsOpaqueBinding(name)) return RejectPackage(result, "opaque_or_external_binding");
            if (name.EndsWith("/", StringComparison.Ordinal)) continue;
            if (name == "[Content_Types].xml") continue; // Already inspected as the part-type catalogue.
            if (!name.EndsWith(".xml", StringComparison.OrdinalIgnoreCase) &&
                !name.EndsWith(".rels", StringComparison.OrdinalIgnoreCase))
            {
                if (!IsStaticBinary(entry, contentTypes))
                    return RejectPackage(result, "unsupported_binary_part");
                continue;
            }
            var document = name == "xl/workbook.xml" ? plan.Workbook : ReadXml(entry, result);
            if (document == null || !InspectXml(document, name, plan, result)) return false;
        }
        return true;
    }

    private static bool InspectXml(XmlDocument document, string part, Plan plan, Preparation result)
    {
        var partTitles = part == "docProps/app.xml" ? StaticPartTitles(document) : new HashSet<XmlElement>();
        foreach (XmlElement node in document.SelectNodes("//*"))
        {
            // These are a saved document inventory, not formula/name bindings.
            if (partTitles.Contains(node)) continue;
            if (node.LocalName == "definedName" && node.NamespaceURI == SpreadsheetNamespace)
            {
                if (!OnlyText(node) || !IsIndependentDefinedName(node.InnerText, plan.SheetNames))
                    return RejectPackage(result, "unresolved_defined_name_expression");
                if (IsAlias(node.GetAttribute("name")) || IsBuiltin(node.GetAttribute("name"))) continue;
            }
            if (ContainsAliasOrEncoding(LeafText(node)) || ContainsAliasAttribute(node))
                return RejectPackage(result, "name_reference_or_encoded_token");
            if (node.LocalName == "f" || node.LocalName == "formula" ||
                node.LocalName == "formula1" || node.LocalName == "formula2")
            {
                if (node.Attributes.Count != 0 || !OnlyText(node) || !ConstantFormula.IsMatch(node.InnerText))
                    return RejectPackage(result, "nonconstant_formula");
                result.ConstantFormulas++;
            }
            if (node.LocalName == "Relationship" && node.NamespaceURI == RelationshipNamespace &&
                node.GetAttribute("TargetMode") == "External")
            {
                Uri target;
                if (node.GetAttribute("Type") != "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" ||
                    !Uri.TryCreate(node.GetAttribute("Target"), UriKind.Absolute, out target) ||
                    (target.Scheme != "http" && target.Scheme != "https"))
                    return RejectPackage(result, "unsupported_external_relationship");
            }
        }
        return true;
    }

    private static bool PlanRenames(Plan plan, Preparation result)
    {
        var scopedAliases = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var alias in plan.Aliases)
        {
            int scope;
            var name = alias.GetAttribute("name");
            if (alias.Attributes.Count != 2 || !alias.HasAttribute("localSheetId") ||
                !int.TryParse(alias.GetAttribute("localSheetId"), NumberStyles.None, CultureInfo.InvariantCulture, out scope) ||
                scope < 0 || scope >= plan.SheetNames.Count ||
                !scopedAliases.Add(name + "|" + scope.ToString(CultureInfo.InvariantCulture)) ||
                !IsReferenceExpression(alias.InnerText, plan.SheetNames, scope))
                return RejectPackage(result, "unsupported_alias_scope_or_expression");
            foreach (XmlAttribute attribute in alias.Attributes)
                if (attribute.NamespaceURI.Length != 0 || (attribute.Name != "name" && attribute.Name != "localSheetId"))
                    return RejectPackage(result, "unsupported_alias_attributes");
            var replacement = "_DSV_unused_" + name + "_S" + scope.ToString(CultureInfo.InvariantCulture) + "_" +
                TextSha256(name + "|" + alias.InnerText + "|" + scope.ToString(CultureInfo.InvariantCulture)).Substring(0, 12);
            if (!plan.DefinedNames.Add(replacement)) return RejectPackage(result, "replacement_name_collision");
            plan.Renames.Add(new Rename { OriginalName = name, LocalSheetIndex = scope,
                Replacement = replacement, ExpressionSha256 = TextSha256(alias.InnerText) });
        }
        return true;
    }

    private static bool IsReferenceExpression(string expression, List<string> sheets, int requiredScope)
    {
        if (expression == "#REF!") return true;
        var offset = 0;
        while (offset < expression.Length)
        {
            var match = LocalReference.Match(expression, offset);
            if (!match.Success || match.Index != offset) return false;
            var sheet = match.Groups["quoted"].Success ? match.Groups["quoted"].Value.Replace("''", "'") : match.Groups["plain"].Value;
            var index = sheets.FindIndex(name => String.Equals(name, sheet, StringComparison.OrdinalIgnoreCase));
            if (index < 0 || (requiredScope >= 0 && index != requiredScope)) return false;
            if (match.Groups["area"].Value != "#REF!")
                foreach (var endpoint in match.Groups["area"].Value.Replace("$", "").Split(':'))
                    if (!ValidEndpoint(endpoint)) return false;
            offset += match.Length;
            if (offset == expression.Length && match.Groups["separator"].Value == ",") return false;
        }
        return offset != 0;
    }

    private static bool IsIndependentDefinedName(string expression, List<string> sheets)
    {
        if (ConstantFormula.IsMatch(expression) || expression == "#REF!") return true;
        if (Regex.IsMatch(expression, "\\A\"(?:[^\"]|\"\")*\"\\z", RegexOptions.CultureInvariant)) return true;
        return IsReferenceExpression(expression, sheets, -1);
    }

    private static HashSet<XmlElement> StaticPartTitles(XmlDocument document)
    {
        var empty = new HashSet<XmlElement>();
        var root = document.DocumentElement;
        if (root == null || root.LocalName != "Properties" || root.NamespaceURI != PropertiesNamespace) return empty;
        var namespaces = new XmlNamespaceManager(document.NameTable);
        namespaces.AddNamespace("p", PropertiesNamespace);
        namespaces.AddNamespace("vt", PropertyTypesNamespace);
        var titles = root.SelectNodes("p:TitlesOfParts", namespaces);
        if (titles.Count != 1) return empty;
        var title = (XmlElement)titles[0];
        if (title.Attributes.Count != 0) return empty;
        XmlElement vector = null;
        foreach (XmlNode child in title.ChildNodes)
        {
            if (child.NodeType == XmlNodeType.Whitespace || child.NodeType == XmlNodeType.SignificantWhitespace) continue;
            if (!(child is XmlElement) || vector != null) return empty;
            vector = (XmlElement)child;
        }
        int size;
        if (vector == null || vector.LocalName != "vector" || vector.NamespaceURI != PropertyTypesNamespace ||
            vector.Attributes.Count != 2 || vector.GetAttribute("baseType") != "lpstr" ||
            !int.TryParse(vector.GetAttribute("size"), NumberStyles.None, CultureInfo.InvariantCulture, out size)) return empty;
        var result = new HashSet<XmlElement>();
        foreach (XmlNode child in vector.ChildNodes)
        {
            if (child.NodeType == XmlNodeType.Whitespace || child.NodeType == XmlNodeType.SignificantWhitespace) continue;
            var value = child as XmlElement;
            if (value == null || value.LocalName != "lpstr" || value.NamespaceURI != PropertyTypesNamespace ||
                value.Attributes.Count != 0 || !OnlyText(value)) return empty;
            result.Add(value);
        }
        return result.Count == size ? result : empty;
    }

    private static bool ValidEndpoint(string endpoint)
    {
        var index = 0;
        var column = 0;
        while (index < endpoint.Length && endpoint[index] >= 'A' && endpoint[index] <= 'Z')
            column = column * 26 + endpoint[index++] - 'A' + 1;
        if (index > 0 && (column < 1 || column > 16384)) return false;
        if (index == endpoint.Length) return true;
        int row;
        return int.TryParse(endpoint.Substring(index), NumberStyles.None, CultureInfo.InvariantCulture, out row) && row >= 1 && row <= 1048576;
    }

    private static bool IsAlias(string name) { return name == "Print_Area" || name == "Print_Titles"; }
    private static bool IsBuiltin(string name) { return name == "_xlnm.Print_Area" || name == "_xlnm.Print_Titles"; }

    private static bool IsOpaqueBinding(string name)
    {
        var lower = name.ToLowerInvariant();
        foreach (var token in new[] { "externallinks/", "connections.xml", "vbaproject", "/querytables/", "/macrosheets/",
            "/dialogsheets/", "/embeddings/", "customxml/", "/activex/", "/ctrlprops/", "customui/", "/webextensions/" })
            if (lower.Contains(token)) return true;
        return false;
    }

    private static Dictionary<string, string> ReadContentTypes(ZipArchive source, Preparation result)
    {
        var entry = source.GetEntry("[Content_Types].xml");
        if (entry == null) { RejectPackage(result, "content_types_missing"); return null; }
        var document = ReadXml(entry, result);
        if (document == null) return null;
        if (document.DocumentElement == null || document.DocumentElement.LocalName != "Types" ||
            document.DocumentElement.NamespaceURI != ContentTypeNamespace)
        { RejectPackage(result, "unsupported_content_types"); return null; }
        var types = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (XmlNode child in document.DocumentElement.ChildNodes)
        {
            var node = child as XmlElement;
            if (node == null)
            {
                if (child.NodeType == XmlNodeType.Whitespace || child.NodeType == XmlNodeType.SignificantWhitespace) continue;
                RejectPackage(result, "unsupported_content_types");
                return null;
            }
            if (node.NamespaceURI != ContentTypeNamespace || (node.LocalName != "Default" && node.LocalName != "Override"))
            { RejectPackage(result, "unsupported_content_types"); return null; }
            var key = node.LocalName == "Default" ? "*." + node.GetAttribute("Extension") : node.GetAttribute("PartName").TrimStart('/');
            if (types.ContainsKey(key)) { RejectPackage(result, "duplicate_content_type"); return null; }
            types.Add(key, node.GetAttribute("ContentType"));
        }
        return types;
    }

    internal static bool IsStaticBinary(ZipArchiveEntry entry, Dictionary<string, string> contentTypes)
    {
        string type;
        if (!contentTypes.TryGetValue(entry.FullName, out type) &&
            !contentTypes.TryGetValue("*" + Path.GetExtension(entry.FullName), out type)) return false;
        if (entry.FullName.StartsWith("xl/media/", StringComparison.Ordinal) &&
            Array.IndexOf(new[] { "image/png", "image/jpeg", "image/gif", "image/bmp", "image/tiff", "image/x-wmf", "image/x-emf" }, type) >= 0)
            return true;
        if (!entry.FullName.StartsWith("xl/printerSettings/", StringComparison.Ordinal) || type != PrinterContentType ||
            entry.Length < 72 || entry.Length > PartBudgetBytes) return false;
        // PrinterSettings is a DEVMODE blob, not a formula or named-range source.
        // Keep driver-private bytes unchanged; unfamiliar lengths retain the blocker.
        using (var stream = entry.Open())
        {
            var header = new byte[72];
            var read = 0;
            while (read < header.Length)
            {
                var count = stream.Read(header, read, header.Length - read);
                if (count == 0) return false;
                read += count;
            }
            var size = header[68] | header[69] << 8;
            var extra = header[70] | header[71] << 8;
            return size >= 72 && (long)size + extra == entry.Length;
        }
    }

    private static XmlDocument ReadXml(ZipArchiveEntry entry, Preparation result)
    {
        if (entry.Length > PartBudgetBytes || entry.Length > PackageBudgetBytes - result.InspectedXmlBytes)
        { RejectPackage(result, "inspection_budget_exceeded"); return null; }
        var settings = new XmlReaderSettings { DtdProcessing = DtdProcessing.Prohibit, XmlResolver = null,
            MaxCharactersInDocument = PartBudgetBytes };
        var document = new XmlDocument { PreserveWhitespace = true, XmlResolver = null };
        using (var input = entry.Open())
        using (var reader = XmlReader.Create(input, settings)) document.Load(reader);
        result.InspectedXmlParts++;
        result.InspectedXmlBytes += entry.Length;
        return document;
    }

    private static bool ContainsAliasOrEncoding(string text)
    {
        // Decode once: _x005F_x0050_ denotes a literal escape, not recursive code.
        var decoded = EncodedCharacter.Replace(text, match =>
            ((char)Convert.ToUInt16(match.Value.Substring(2, 4), 16)).ToString());
        return text.IndexOf("print_area", StringComparison.OrdinalIgnoreCase) >= 0 ||
            text.IndexOf("print_titles", StringComparison.OrdinalIgnoreCase) >= 0 ||
            decoded.IndexOf("print_area", StringComparison.OrdinalIgnoreCase) >= 0 ||
            decoded.IndexOf("print_titles", StringComparison.OrdinalIgnoreCase) >= 0;
    }

    private static bool ContainsAliasAttribute(XmlElement node)
    {
        foreach (XmlAttribute attribute in node.Attributes)
            if (ContainsAliasOrEncoding(attribute.Value)) return true;
        return false;
    }

    private static bool OnlyText(XmlElement node)
    {
        foreach (XmlNode child in node.ChildNodes)
            if (child.NodeType != XmlNodeType.Text) return false;
        return true;
    }

    private static string LeafText(XmlElement node)
    {
        var text = new StringBuilder();
        foreach (XmlNode child in node.ChildNodes)
            if (child.NodeType == XmlNodeType.Text || child.NodeType == XmlNodeType.CDATA) text.Append(child.Value);
        return text.ToString();
    }

    private static void ApplyRenames(Plan plan)
    {
        for (var index = 0; index < plan.Aliases.Count; index++)
            plan.Aliases[index].SetAttribute("name", plan.Renames[index].Replacement);
    }

    private static void WriteCopy(ZipArchive source, Stream destination, XmlDocument workbook)
    {
        using (var output = new ZipArchive(destination, ZipArchiveMode.Create, true))
            foreach (var entry in source.Entries)
            {
                var copy = output.CreateEntry(entry.FullName, CompressionLevel.Fastest);
                copy.LastWriteTime = entry.LastWriteTime;
                using (var target = copy.Open())
                    if (entry.FullName == "xl/workbook.xml") workbook.Save(target);
                    else using (var input = entry.Open()) input.CopyTo(target);
            }
    }

    private static Plan Reject(Preparation result, string reason) { RejectPackage(result, reason); return null; }
    private static bool RejectPackage(Preparation result, string reason)
    {
        result.Status = "rejected";
        result.Reason = reason;
        return false;
    }

    private static string FileSha256(string path)
    {
        using (var input = File.OpenRead(path))
        using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(input));
    }
    private static string TextSha256(string text)
    {
        using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(Encoding.UTF8.GetBytes(text)));
    }
    private static string Hex(byte[] bytes) { return BitConverter.ToString(bytes).Replace("-", "").ToLowerInvariant(); }
}
