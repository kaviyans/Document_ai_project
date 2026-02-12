import asyncio
from typing import List, Dict, Any, Optional
from pathlib import Path
import pandas as pd
import numpy as np

from app.services.ingestion.base_loader import BaseLoader, DocumentLoadResult, LoadedContent
from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class DataFrameLoadResult:
    
    def __init__(
        self,
        success: bool,
        dataframe: Optional[pd.DataFrame] = None,
        metadata: Dict[str, Any] = None,
        error_message: Optional[str] = None
    ):
        self.success = success
        self.dataframe = dataframe
        self.metadata = metadata or {}
        self.error_message = error_message


class CSVLoader(BaseLoader):
    
    supported_types = [FileType.CSV]
    
    def can_handle(self, file_type: FileType) -> bool:
        return file_type == FileType.CSV
    
    async def load(self, file_path: str) -> DocumentLoadResult:
        try:
            df_result = await self.load_dataframe(file_path)
            
            if not df_result.success:
                return self._create_error_result(df_result.error_message)
            
            contents = self._create_text_representation(df_result.dataframe)
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=df_result.metadata
            )
            
        except Exception as e:
            return self._create_error_result(f"Failed to load CSV: {str(e)}")
    
    async def load_dataframe(self, file_path: str) -> DataFrameLoadResult:
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._load_csv_dataframe,
                file_path
            )
            return result
            
        except Exception as e:
            return DataFrameLoadResult(
                success=False,
                error_message=f"Failed to load CSV DataFrame: {str(e)}"
            )
    
    def _load_csv_dataframe(self, file_path: str) -> DataFrameLoadResult:
        try:
            encodings = ['utf-8', 'latin-1', 'iso-8859-1', 'cp1252']
            df = None
            
            for encoding in encodings:
                try:
                    df = pd.read_csv(
                        file_path,
                        encoding=encoding,
                        low_memory=False,
                        on_bad_lines='warn'
                    )
                    break
                except UnicodeDecodeError:
                    continue
                except Exception as e:
                    if "codec" not in str(e).lower():
                        raise
            
            if df is None:
                return DataFrameLoadResult(
                    success=False,
                    error_message="Could not decode CSV with any supported encoding"
                )
            
            df.columns = df.columns.str.strip()
            
            metadata = self._extract_dataframe_metadata(df, file_path)
            
            self.logger.info(f"Loaded CSV with {len(df)} rows, {len(df.columns)} columns")
            
            return DataFrameLoadResult(
                success=True,
                dataframe=df,
                metadata=metadata
            )
            
        except Exception as e:
            return DataFrameLoadResult(
                success=False,
                error_message=f"CSV parsing error: {str(e)}"
            )
    
    def _extract_dataframe_metadata(self, df: pd.DataFrame, file_path: str) -> Dict[str, Any]:
        metadata = self._extract_metadata(file_path)
        
        dtypes_dict = {}
        for col in df.columns:
            dtype = str(df[col].dtype)
            dtypes_dict[col] = dtype
        
        numerical_stats = {}
        for col in df.select_dtypes(include=[np.number]).columns:
            numerical_stats[col] = {
                "min": float(df[col].min()) if not pd.isna(df[col].min()) else None,
                "max": float(df[col].max()) if not pd.isna(df[col].max()) else None,
                "mean": float(df[col].mean()) if not pd.isna(df[col].mean()) else None,
                "sum": float(df[col].sum()) if not pd.isna(df[col].sum()) else None,
            }
        
        metadata.update({
            "row_count": len(df),
            "column_count": len(df.columns),
            "column_names": df.columns.tolist(),
            "data_types": dtypes_dict,
            "numerical_columns": df.select_dtypes(include=[np.number]).columns.tolist(),
            "categorical_columns": df.select_dtypes(include=['object', 'category']).columns.tolist(),
            "null_counts": df.isnull().sum().to_dict(),
            "numerical_stats": numerical_stats,
        })
        
        return metadata
    
    def _create_text_representation(self, df: pd.DataFrame) -> List[LoadedContent]:
        contents: List[LoadedContent] = []
        
        schema_text = "Dataset Schema:\n"
        schema_text += f"Columns: {', '.join(df.columns.tolist())}\n"
        schema_text += "\nColumn Details:\n"
        
        for col in df.columns:
            dtype = str(df[col].dtype)
            non_null = df[col].notna().sum()
            schema_text += f"- {col}: {dtype} ({non_null} non-null values)\n"
            
            if df[col].dtype == 'object':
                unique_vals = df[col].dropna().unique()[:5]
                schema_text += f"  Sample values: {', '.join(str(v) for v in unique_vals)}\n"
        
        contents.append(LoadedContent(
            text=schema_text,
            metadata={"type": "schema"},
            section="Data Schema"
        ))
        
        sample_text = "Sample Data (first 5 rows):\n"
        sample_text += df.head().to_string()
        
        contents.append(LoadedContent(
            text=sample_text,
            metadata={"type": "sample"},
            section="Sample Data"
        ))
        
        numerical_cols = df.select_dtypes(include=[np.number]).columns
        if len(numerical_cols) > 0:
            stats_text = "Numerical Column Statistics:\n"
            stats_text += df[numerical_cols].describe().to_string()
            
            contents.append(LoadedContent(
                text=stats_text,
                metadata={"type": "statistics"},
                section="Statistics"
            ))
        
        return contents
