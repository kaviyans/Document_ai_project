import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
import pandas as pd
import numpy as np

from app.services.ingestion.base_loader import BaseLoader, DocumentLoadResult, LoadedContent
from app.services.ingestion.csv_loader import DataFrameLoadResult
from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class ExcelLoadResult:
    
    def __init__(
        self,
        success: bool,
        dataframes: Dict[str, pd.DataFrame] = None,
        metadata: Dict[str, Any] = None,
        error_message: Optional[str] = None
    ):
        self.success = success
        self.dataframes = dataframes or {}
        self.metadata = metadata or {}
        self.error_message = error_message
    
    @property
    def primary_dataframe(self) -> Optional[pd.DataFrame]:
        if self.dataframes:
            return list(self.dataframes.values())[0]
        return None
    
    @property
    def sheet_names(self) -> List[str]:
        return list(self.dataframes.keys())


class ExcelLoader(BaseLoader):
    
    supported_types = [FileType.XLS, FileType.XLSX]
    
    def can_handle(self, file_type: FileType) -> bool:
        return file_type in [FileType.XLS, FileType.XLSX]
    
    async def load(self, file_path: str) -> DocumentLoadResult:
        try:
            excel_result = await self.load_excel(file_path)
            
            if not excel_result.success:
                return self._create_error_result(excel_result.error_message)
            
            contents = self._create_text_representation(excel_result)
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=excel_result.metadata
            )
            
        except Exception as e:
            return self._create_error_result(f"Failed to load Excel: {str(e)}")
    
    async def load_excel(self, file_path: str) -> ExcelLoadResult:
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._load_excel_dataframes,
                file_path
            )
            return result
            
        except Exception as e:
            return ExcelLoadResult(
                success=False,
                error_message=f"Failed to load Excel: {str(e)}"
            )
    
    def _load_excel_dataframes(self, file_path: str) -> ExcelLoadResult:
        try:
            file_ext = Path(file_path).suffix.lower()
            engine = 'xlrd' if file_ext == '.xls' else 'openpyxl'
            
            excel_file = pd.ExcelFile(file_path, engine=engine)
            sheet_names = excel_file.sheet_names
            
            dataframes: Dict[str, pd.DataFrame] = {}
            all_metadata: Dict[str, Any] = self._extract_metadata(file_path)
            all_metadata["sheet_names"] = sheet_names
            all_metadata["sheet_count"] = len(sheet_names)
            
            sheet_metadata = {}
            total_rows = 0
            total_columns = 0
            
            for sheet_name in sheet_names:
                df = pd.read_excel(
                    excel_file,
                    sheet_name=sheet_name,
                    engine=engine
                )
                
                df.columns = df.columns.astype(str).str.strip()
                
                dataframes[sheet_name] = df
                
                sheet_meta = self._extract_sheet_metadata(df, sheet_name)
                sheet_metadata[sheet_name] = sheet_meta
                
                total_rows += len(df)
                total_columns = max(total_columns, len(df.columns))
            
            all_metadata["sheet_metadata"] = sheet_metadata
            all_metadata["total_rows"] = total_rows
            all_metadata["total_columns"] = total_columns
            
            if dataframes:
                primary_df = list(dataframes.values())[0]
                all_metadata["column_names"] = primary_df.columns.tolist()
                all_metadata["row_count"] = len(primary_df)
                all_metadata["column_count"] = len(primary_df.columns)
            
            self.logger.info(
                f"Loaded Excel with {len(sheet_names)} sheets, "
                f"{total_rows} total rows: {file_path}"
            )
            
            return ExcelLoadResult(
                success=True,
                dataframes=dataframes,
                metadata=all_metadata
            )
            
        except Exception as e:
            return ExcelLoadResult(
                success=False,
                error_message=f"Excel parsing error: {str(e)}"
            )
    
    def _extract_sheet_metadata(self, df: pd.DataFrame, sheet_name: str) -> Dict[str, Any]:
        dtypes_dict = {}
        for col in df.columns:
            dtype = str(df[col].dtype)
            dtypes_dict[col] = dtype
        
        numerical_stats = {}
        numerical_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numerical_cols:
            try:
                numerical_stats[col] = {
                    "min": float(df[col].min()) if pd.notna(df[col].min()) else None,
                    "max": float(df[col].max()) if pd.notna(df[col].max()) else None,
                    "sum": float(df[col].sum()) if pd.notna(df[col].sum()) else None,
                    "mean": float(df[col].mean()) if pd.notna(df[col].mean()) else None,
                    "count": int(df[col].count()),
                }
            except Exception:
                continue
        
        return {
            "sheet_name": sheet_name,
            "row_count": len(df),
            "column_count": len(df.columns),
            "column_names": df.columns.tolist(),
            "data_types": dtypes_dict,
            "numerical_columns": numerical_cols.tolist(),
            "categorical_columns": df.select_dtypes(include=['object', 'category']).columns.tolist(),
            "null_counts": df.isnull().sum().to_dict(),
            "numerical_stats": numerical_stats,
        }
    
    def _create_text_representation(self, excel_result: ExcelLoadResult) -> List[LoadedContent]:
        contents: List[LoadedContent] = []
        
        for sheet_name, df in excel_result.dataframes.items():
            schema_text = f"Sheet: {sheet_name}\n"
            schema_text += f"Rows: {len(df)}, Columns: {len(df.columns)}\n\n"
            schema_text += "Columns:\n"
            
            for col in df.columns:
                dtype = str(df[col].dtype)
                non_null = df[col].notna().sum()
                schema_text += f"- {col} ({dtype}): {non_null} values\n"
                
                if df[col].dtype == 'object':
                    unique_vals = df[col].dropna().unique()[:5]
                    if len(unique_vals) > 0:
                        schema_text += f"  Examples: {', '.join(str(v) for v in unique_vals)}\n"
            
            contents.append(LoadedContent(
                text=schema_text,
                metadata={"type": "schema", "sheet": sheet_name},
                section=f"{sheet_name} - Schema"
            ))
            
            sample_text = f"Sample Data from {sheet_name} (first 10 rows):\n"
            sample_text += df.head(10).to_string(index=False)
            
            contents.append(LoadedContent(
                text=sample_text,
                metadata={"type": "sample", "sheet": sheet_name},
                section=f"{sheet_name} - Sample"
            ))
            
            numerical_cols = df.select_dtypes(include=[np.number]).columns
            if len(numerical_cols) > 0:
                stats_text = f"Statistics for {sheet_name}:\n"
                stats_text += df[numerical_cols].describe().to_string()
                
                contents.append(LoadedContent(
                    text=stats_text,
                    metadata={"type": "statistics", "sheet": sheet_name},
                    section=f"{sheet_name} - Statistics"
                ))
        
        return contents
    
    async def get_dataframe_for_query(
        self,
        file_path: str,
        sheet_name: Optional[str] = None
    ) -> DataFrameLoadResult:
        excel_result = await self.load_excel(file_path)
        
        if not excel_result.success:
            return DataFrameLoadResult(
                success=False,
                error_message=excel_result.error_message
            )
        
        if sheet_name and sheet_name in excel_result.dataframes:
            df = excel_result.dataframes[sheet_name]
        else:
            df = excel_result.primary_dataframe
        
        if df is None:
            return DataFrameLoadResult(
                success=False,
                error_message="No data found in Excel file"
            )
        
        return DataFrameLoadResult(
            success=True,
            dataframe=df,
            metadata=excel_result.metadata
        )
