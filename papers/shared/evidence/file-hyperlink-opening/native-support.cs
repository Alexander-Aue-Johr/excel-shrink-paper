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
    private const string ChartNamespace = "http://schemas.openxmlformats.org/drawingml/2006/chart";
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
        public int IndependentConditionalFormulas;
        public int IndependentLocalFormulas;
        public int IndependentChartReferences;
        public int IndependentSharedFormulas;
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
            if (result.IndependentSharedFormulas > 0)
                result.Reason = "closed_shared_local_name_independent_package";
            else if (result.IndependentLocalFormulas > 0 || result.IndependentChartReferences > 0)
                result.Reason = "closed_local_name_independent_package";
            else if (result.IndependentConditionalFormulas > 0)
                result.Reason = "closed_local_error_predicate_package";
            else result.Reason = "closed_constant_formula_package";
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
        var sharedFormulas = IndependentSharedFormulaNodes(document, part);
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
                if (sharedFormulas.Contains(node))
                {
                    result.IndependentSharedFormulas++;
                    continue;
                }
                if (IsDirectLocalChartRange(node, part, plan))
                {
                    result.IndependentChartReferences++;
                    continue;
                }
                if (IsIndependentErrorPredicate(node, part))
                {
                    result.IndependentConditionalFormulas++;
                    continue;
                }
                if (node.Attributes.Count == 0 && OnlyText(node) && ConstantFormula.IsMatch(node.InnerText))
                {
                    result.ConstantFormulas++;
                    continue;
                }
                if (IsIndependentLocalFormula(node, part))
                {
                    result.IndependentLocalFormulas++;
                    continue;
                }
                return RejectPackage(result, "nonconstant_formula");
            }
            if (node.LocalName == "Relationship" && node.NamespaceURI == RelationshipNamespace &&
                node.GetAttribute("TargetMode") == "External")
            {
                if (node.GetAttribute("Type") != "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" ||
                    !IsIndependentNavigationTarget(node.GetAttribute("Target")))
                    return RejectPackage(result, "unsupported_external_relationship");
            }
        }
        return true;
    }

    // Navigation URIs do not evaluate the current workbook's defined names.
    // File targets remain opaque strings: this inspector never opens them.
    private static bool IsIndependentNavigationTarget(string value)
    {
        Uri target;
        if (!Uri.TryCreate(value, UriKind.Absolute, out target)) return false;
        if (target.Scheme == "http" || target.Scheme == "https") return true;
        return value.StartsWith("file:", StringComparison.OrdinalIgnoreCase)
            && value.IndexOf('?') < 0 && value.IndexOf('#') < 0
            && target.IsFile && target.Fragment.Length == 0 && target.Query.Length == 0;
    }

    // This closes name lookup only. The referenced cell and conditional format
    // remain unchanged; their visual comparison is still required.
    private static bool IsIndependentErrorPredicate(XmlElement node, string part)
    {
        if (!part.StartsWith("xl/worksheets/", StringComparison.Ordinal) ||
            !part.EndsWith(".xml", StringComparison.Ordinal) ||
            node.LocalName != "formula" || node.NamespaceURI != SpreadsheetNamespace ||
            node.Attributes.Count != 0 || !OnlyText(node)) return false;
        var rule = node.ParentNode as XmlElement;
        var formatting = rule == null ? null : rule.ParentNode as XmlElement;
        if (rule == null || rule.LocalName != "cfRule" ||
            rule.NamespaceURI != SpreadsheetNamespace || rule.GetAttribute("type") != "containsErrors" ||
            formatting == null || formatting.LocalName != "conditionalFormatting" ||
            formatting.NamespaceURI != SpreadsheetNamespace) return false;
        var match = Regex.Match(node.InnerText,
            @"\AISERROR\((?<cell>\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6})\)\z",
            RegexOptions.CultureInvariant);
        return match.Success && ValidEndpoint(match.Groups["cell"].Value.Replace("$", ""));
    }

    private static bool IsDirectLocalChartRange(XmlElement node, string part, Plan plan)
    {
        if (!part.StartsWith("xl/charts/", StringComparison.Ordinal) ||
            !part.EndsWith(".xml", StringComparison.Ordinal) ||
            node.LocalName != "f" || node.NamespaceURI != ChartNamespace ||
            node.Attributes.Count != 0 || !OnlyText(node)) return false;
        var root = node.OwnerDocument.DocumentElement;
        var parent = node.ParentNode as XmlElement;
        if (root == null || root.LocalName != "chartSpace" || root.NamespaceURI != ChartNamespace ||
            parent == null || parent.NamespaceURI != ChartNamespace ||
            (parent.LocalName != "numRef" && parent.LocalName != "strRef")) return false;
        return IsReferenceExpression(node.InnerText, plan.SheetNames, -1);
    }


    private static bool IsIndependentLocalFormula(XmlElement node, string part)
    {
        if (!part.StartsWith("xl/worksheets/", StringComparison.Ordinal) ||
            !part.EndsWith(".xml", StringComparison.Ordinal) ||
            node.NamespaceURI != SpreadsheetNamespace ||
            node.Attributes.Count != 0 || !OnlyText(node)) return false;
        var root = node.OwnerDocument.DocumentElement;
        if (root == null || root.LocalName != "worksheet" ||
            root.NamespaceURI != SpreadsheetNamespace) return false;
        var parent = node.ParentNode as XmlElement;
        if (node.LocalName == "f")
        {
            var row = parent == null ? null : parent.ParentNode as XmlElement;
            var data = row == null ? null : row.ParentNode as XmlElement;
            if (parent == null || parent.LocalName != "c" ||
                parent.NamespaceURI != SpreadsheetNamespace ||
                row == null || row.LocalName != "row" ||
                row.NamespaceURI != SpreadsheetNamespace ||
                data == null || data.LocalName != "sheetData" ||
                data.NamespaceURI != SpreadsheetNamespace ||
                data.ParentNode != root) return false;
        }
        else if (node.LocalName == "formula")
        {
            var formatting = parent == null ? null : parent.ParentNode as XmlElement;
            if (parent == null || parent.LocalName != "cfRule" ||
                parent.NamespaceURI != SpreadsheetNamespace ||
                Array.IndexOf(new[] { "expression", "cellIs", "containsErrors" },
                    parent.GetAttribute("type")) < 0 ||
                formatting == null || formatting.LocalName != "conditionalFormatting" ||
                formatting.NamespaceURI != SpreadsheetNamespace ||
                formatting.ParentNode != root) return false;
        }
        else return false;
        return LocalExpressionReader.Accepts(node.InnerText);
    }

    // Close name dependencies without evaluating a value or constructing an AST.
    // Operator precedence is irrelevant to this limited proof.
    private sealed class LocalExpressionReader
    {
        private static readonly Regex Number = new Regex(
            @"\G(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?",
            RegexOptions.CultureInvariant);
        private static readonly Regex Cell = new Regex(
            @"\G\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}",
            RegexOptions.CultureInvariant);
        private readonly string expression;
        private int position;
        private int tokens;
        private int depth;

        private LocalExpressionReader(string expression)
        {
            this.expression = expression;
        }

        public static bool Accepts(string expression)
        {
            if (String.IsNullOrWhiteSpace(expression) || expression.Length > 65536)
                return false;
            var reader = new LocalExpressionReader(expression);
            if (!reader.ReadExpression()) return false;
            reader.SkipWhitespace();
            return reader.position == expression.Length && reader.depth == 0;
        }

        private bool ReadExpression()
        {
            if (!ReadOperand()) return false;
            while (true)
            {
                SkipWhitespace();
                if (position == expression.Length ||
                    expression[position] == ',' || expression[position] == ')')
                    return true;
                var symbol = expression[position];
                if ("+-*/^&=<>".IndexOf(symbol) < 0 || !Step()) return false;
                position++;
                if (position < expression.Length && (symbol == '<' || symbol == '>') &&
                    (expression[position] == '=' || symbol == '<' && expression[position] == '>'))
                    position++;
                if (!ReadOperand()) return false;
            }
        }

        private bool ReadOperand()
        {
            SkipWhitespace();
            while (position < expression.Length &&
                   (expression[position] == '+' || expression[position] == '-'))
            {
                if (!Step()) return false;
                position++;
                SkipWhitespace();
            }
            if (!Step() || !ReadPrimary()) return false;
            SkipWhitespace();
            while (position < expression.Length && expression[position] == '%')
            {
                if (!Step()) return false;
                position++;
                SkipWhitespace();
            }
            return true;
        }

        private bool ReadPrimary()
        {
            if (position == expression.Length) return false;
            var symbol = expression[position];
            if (symbol == '(')
            {
                position++;
                if (++depth > 64 || !ReadExpression() || !Take(')')) return false;
                depth--;
                return true;
            }
            if (symbol == '"') return ReadString();
            if (symbol >= '0' && symbol <= '9' || symbol == '.')
            {
                var number = Number.Match(expression, position);
                if (!number.Success) return false;
                position += number.Length;
                return !AtIdentifierCharacter();
            }
            var start = position;
            if (symbol >= 'A' && symbol <= 'Z')
            {
                while (AtIdentifierCharacter()) position++;
                var name = expression.Substring(start, position - start);
                SkipWhitespace();
                if (position < expression.Length && expression[position] == '(')
                    return ReadFunction(name);
                position = start;
            }
            if (!ReadCell()) return false;
            SkipWhitespace();
            if (position < expression.Length && expression[position] == ':')
            {
                position++;
                SkipWhitespace();
                return Step() && ReadCell();
            }
            return true;
        }

        private bool ReadFunction(string name)
        {
            int minimum, maximum;
            switch (name)
            {
                case "SUM": minimum = 1; maximum = 255; break;
                case "ROUND": minimum = maximum = 2; break;
                case "IF": minimum = 2; maximum = 3; break;
                case "LEFT": minimum = 1; maximum = 2; break;
                case "ISERROR": minimum = maximum = 1; break;
                default: return false;
            }
            position++;
            if (++depth > 64) return false;
            var arguments = 0;
            while (true)
            {
                if (++arguments > maximum || !ReadExpression()) return false;
                if (Take(')')) break;
                if (!Take(',')) return false;
            }
            depth--;
            return arguments >= minimum;
        }

        private bool ReadCell()
        {
            var cell = Cell.Match(expression, position);
            if (!cell.Success || !ValidEndpoint(cell.Value.Replace("$", ""))) return false;
            position += cell.Length;
            return !AtIdentifierCharacter() &&
                (position == expression.Length || expression[position] != '$');
        }

        private bool ReadString()
        {
            position++;
            while (position < expression.Length)
            {
                if (expression[position++] != '"') continue;
                if (position < expression.Length && expression[position] == '"')
                {
                    position++;
                    continue;
                }
                return true;
            }
            return false;
        }

        private bool AtIdentifierCharacter()
        {
            if (position == expression.Length) return false;
            var symbol = expression[position];
            return symbol >= 'A' && symbol <= 'Z' ||
                symbol >= 'a' && symbol <= 'z' ||
                symbol >= '0' && symbol <= '9' || symbol == '_' || symbol == '.';
        }

        private bool Step()
        {
            return ++tokens <= 4096;
        }

        private bool Take(char symbol)
        {
            SkipWhitespace();
            if (position == expression.Length || expression[position] != symbol) return false;
            position++;
            return Step();
        }

        private void SkipWhitespace()
        {
            while (position < expression.Length && Char.IsWhiteSpace(expression[position]))
                position++;
        }
    }


    // Shared followers contain no expression of their own. Admit a group only
    // when its entire one-dimensional range is present and its master is closed.
    private static HashSet<XmlElement> IndependentSharedFormulaNodes(XmlDocument document, string part)
    {
        var empty = new HashSet<XmlElement>();
        var root = document.DocumentElement;
        if (!part.StartsWith("xl/worksheets/", StringComparison.Ordinal) ||
            !part.EndsWith(".xml", StringComparison.Ordinal) || root == null ||
            root.LocalName != "worksheet" || root.NamespaceURI != SpreadsheetNamespace)
            return empty;

        var groups = new Dictionary<uint, List<XmlElement>>();
        var count = 0;
        foreach (XmlElement formula in document.GetElementsByTagName("f", SpreadsheetNamespace))
        {
            if (formula.GetAttribute("t") != "shared") continue;
            uint identifier;
            string address;
            if (++count > 4096 || !OnlyText(formula) ||
                !TrySharedCellOwner(formula, root, out address) ||
                !UInt32.TryParse(formula.GetAttribute("si"), NumberStyles.None,
                    CultureInfo.InvariantCulture, out identifier)) return empty;
            foreach (XmlAttribute attribute in formula.Attributes)
                if (attribute.NamespaceURI.Length != 0 ||
                    (attribute.Name != "t" && attribute.Name != "si" && attribute.Name != "ref"))
                    return empty;
            List<XmlElement> members;
            if (!groups.TryGetValue(identifier, out members))
            {
                members = new List<XmlElement>();
                groups.Add(identifier, members);
            }
            members.Add(formula);
        }

        var qualified = new HashSet<XmlElement>();
        foreach (var group in groups.Values)
        {
            XmlElement master = null;
            foreach (var formula in group)
            {
                if (formula.InnerText.Length == 0)
                {
                    if (formula.Attributes.Count != 2 || formula.HasAttribute("ref")) return empty;
                    continue;
                }
                if (master != null || formula.Attributes.Count != 3 ||
                    !formula.HasAttribute("ref") || !LocalExpressionReader.Accepts(formula.InnerText))
                    return empty;
                master = formula;
            }
            if (master == null) return empty;
            var endpoints = master.GetAttribute("ref").Split(':');
            int firstColumn, firstRow, lastColumn, lastRow;
            if (endpoints.Length != 2 ||
                !TryLocalCellPosition(endpoints[0], out firstColumn, out firstRow) ||
                !TryLocalCellPosition(endpoints[1], out lastColumn, out lastRow) ||
                firstColumn > lastColumn || firstRow > lastRow ||
                (firstColumn != lastColumn && firstRow != lastRow)) return empty;
            var expected = (long)(lastColumn - firstColumn + 1) * (lastRow - firstRow + 1);
            if (expected != group.Count || expected > 4096) return empty;
            var positions = new HashSet<long>();
            foreach (var formula in group)
            {
                string address;
                int column, row;
                if (!TrySharedCellOwner(formula, root, out address) ||
                    !TryLocalCellPosition(address, out column, out row) ||
                    column < firstColumn || column > lastColumn ||
                    row < firstRow || row > lastRow ||
                    !positions.Add((long)(row - 1) * 16384 + column)) return empty;
                if (formula == master && address != endpoints[0]) return empty;
                qualified.Add(formula);
            }
        }
        return qualified;
    }

    private static bool TrySharedCellOwner(XmlElement formula, XmlElement root, out string address)
    {
        address = null;
        var cell = formula.ParentNode as XmlElement;
        var row = cell == null ? null : cell.ParentNode as XmlElement;
        var data = row == null ? null : row.ParentNode as XmlElement;
        if (cell == null || cell.LocalName != "c" || cell.NamespaceURI != SpreadsheetNamespace ||
            row == null || row.LocalName != "row" || row.NamespaceURI != SpreadsheetNamespace ||
            data == null || data.LocalName != "sheetData" || data.NamespaceURI != SpreadsheetNamespace ||
            data.ParentNode != root) return false;
        var count = 0;
        foreach (XmlNode child in cell.ChildNodes)
            if (child is XmlElement && child.LocalName == "f") count++;
        if (count != 1) return false;
        address = cell.GetAttribute("r");
        int column, addressRow, ownerRow;
        return TryLocalCellPosition(address, out column, out addressRow) &&
            Int32.TryParse(row.GetAttribute("r"), NumberStyles.None,
                CultureInfo.InvariantCulture, out ownerRow) && ownerRow == addressRow;
    }

    private static bool TryLocalCellPosition(string address, out int column, out int row)
    {
        column = row = 0;
        var match = Regex.Match(address, @"\A(?<column>[A-Z]{1,3})(?<row>[1-9][0-9]{0,6})\z",
            RegexOptions.CultureInvariant);
        if (!match.Success || !ValidEndpoint(address) ||
            !Int32.TryParse(match.Groups["row"].Value, NumberStyles.None,
                CultureInfo.InvariantCulture, out row)) return false;
        foreach (var character in match.Groups["column"].Value)
            column = column * 26 + character - 'A' + 1;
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
