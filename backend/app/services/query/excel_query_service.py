from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import pandas as pd
import numpy as np
import re


from app.core.constants import ConfidenceLevel, ERROR_MESSAGES
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client
from app.services.llm.prompts import EXCEL_QUERY_SYSTEM_PROMPT, EXCEL_AGENT_PROMPT, EXCEL_STRICT_RULES
from app.services.storage.mongodb import mongodb_service
from app.services.storage.file_storage import file_storage_service
from app.services.ingestion.csv_loader import CSVLoader
from app.services.ingestion.excel_loader import ExcelLoader
from app.models.schemas.query_schema import QueryResponse, SourceReference, QueryMetadata

logger = get_logger(__name__)


class ExcelQueryService:
    
    def __init__(self):
        self.csv_loader = CSVLoader()
        self.excel_loader = ExcelLoader()
        self._df_cache: Dict[str, pd.DataFrame] = {}
    
    async def query(
        self,
        query: str,
        document_ids: List[str],
        include_reasoning: bool = False
    ) -> QueryResponse:
        start_time = datetime.utcnow()
        
        try:
            dataframes = await self._load_dataframes(document_ids)
            
            if not dataframes:
                return self._create_no_data_response(document_ids, start_time, "No structured data found")
            
            result = await self._execute_query(query, dataframes, include_reasoning)
            
            processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            sources = await self._build_sources(document_ids, result)
            
            return QueryResponse(
                success=True,
                answer=result["answer"],
                confidence=result["confidence"],
                source="excel",
                sources=sources,
                reasoning_steps=result.get("reasoning_steps"),
                table_preview=result.get("table_preview"),
                rows_used=result.get("rows_used"),
                columns_used=result.get("columns_used"),
                metadata=QueryMetadata(
                    intent="excel_query",
                    documents_searched=document_ids,
                    processing_time_ms=processing_time,
                    model_used="groq + pandas"
                )
            )
            
        except Exception as e:
            logger.error(f"Excel query failed: {str(e)}")
            return QueryResponse(
                success=False,
                answer=f"Query processing failed: {str(e)}",
                confidence=ConfidenceLevel.LOW.value,
                source="error"
            )
    
    async def _load_dataframes(self, document_ids: List[str]) -> Dict[str, pd.DataFrame]:
        dataframes = {}
        
        for doc_id in document_ids:
            try:
                if doc_id in self._df_cache:
                    dataframes[doc_id] = self._df_cache[doc_id]
                    continue
                
                doc = await mongodb_service.get_document(doc_id)
                if not doc or not doc.is_structured:
                    continue
                
                if doc.dataframe_path:
                    try:
                        df = await file_storage_service.load_dataframe(doc.dataframe_path)
                        self._df_cache[doc_id] = df
                        dataframes[doc_id] = df
                        continue
                    except Exception:
                        pass
                
                file_path = doc.storage_path
                
                if doc.file_type.value == "csv":
                    result = await self.csv_loader.load_dataframe(file_path)
                else:  # Excel
                    result = await self.excel_loader.get_dataframe_for_query(file_path)
                
                if result.success and result.dataframe is not None:
                    df = result.dataframe
                    self._df_cache[doc_id] = df
                    dataframes[doc_id] = df
                    
            except Exception as e:
                logger.warning(f"Failed to load DataFrame for {doc_id}: {str(e)}")
                continue
        
        return dataframes
    
    async def _execute_query(
        self,
        query: str,
        dataframes: Dict[str, pd.DataFrame],
        include_reasoning: bool
    ) -> Dict[str, Any]:
        if len(dataframes) == 1:
            doc_id, df = list(dataframes.items())[0]
        else:
            df = self._select_best_dataframe(query, dataframes)
            doc_id = list(dataframes.keys())[0]
        
        df_info = self._get_dataframe_info(df)
        
        direct_result = await self._try_direct_execution(query, df)
        if direct_result["success"]:
            return direct_result
        
        return await self._llm_guided_execution(query, df, df_info, include_reasoning)
    
    def _select_best_dataframe(self, query: str, dataframes: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        query_lower = query.lower()
        best_df = None
        best_score = -1
        
        for doc_id, df in dataframes.items():
            score = sum(1 for col in df.columns if col.lower() in query_lower)
            if score > best_score:
                best_score = score
                best_df = df
        
        return best_df or list(dataframes.values())[0]
    
    def _get_dataframe_info(self, df: pd.DataFrame) -> Dict[str, Any]:
        return {
            "columns": df.columns.tolist(),
            "row_count": len(df),
            "dtypes": {col: str(df[col].dtype) for col in df.columns},
            "sample_data": df.head(5).to_string(index=False),
            "numerical_columns": df.select_dtypes(include=[np.number]).columns.tolist(),
            "categorical_columns": df.select_dtypes(include=['object', 'category']).columns.tolist(),
        }
    
    async def _try_direct_execution(self, query: str, df: pd.DataFrame) -> Dict[str, Any]:
        query_lower = query.lower()
        
        try:
            sum_match = re.search(r'(?:total|sum)\s+(?:of\s+)?["\']?(\w+)["\']?', query_lower)
            if sum_match:
                col_name = self._find_column(sum_match.group(1), df)
                if col_name and df[col_name].dtype in [np.int64, np.float64, 'int64', 'float64']:
                    result = df[col_name].sum()
                    return {
                        "success": True,
                        "answer": f"The total sum of {col_name} is {result:,.2f}",
                        "confidence": ConfidenceLevel.HIGH.value,
                        "columns_used": [col_name],
                        "rows_used": list(range(len(df))),
                        "reasoning_steps": [
                            f"Identified column: {col_name}",
                            f"Applied sum() operation",
                            f"Result: {result:,.2f}"
                        ]
                    }
            
            avg_match = re.search(r'(?:average|mean)\s+(?:of\s+)?["\']?(\w+)["\']?', query_lower)
            if avg_match:
                col_name = self._find_column(avg_match.group(1), df)
                if col_name and df[col_name].dtype in [np.int64, np.float64, 'int64', 'float64']:
                    result = df[col_name].mean()
                    return {
                        "success": True,
                        "answer": f"The average of {col_name} is {result:,.2f}",
                        "confidence": ConfidenceLevel.HIGH.value,
                        "columns_used": [col_name],
                        "reasoning_steps": [
                            f"Identified column: {col_name}",
                            f"Applied mean() operation",
                            f"Result: {result:,.2f}"
                        ]
                    }
            
            count_match = re.search(r'(?:count|how many)\s+(?:rows?|records?|entries?)?', query_lower)
            if count_match:
                filter_match = re.search(r'where\s+["\']?(\w+)["\']?\s*(?:=|is|equals?)\s*["\']?([^"\']+)["\']?', query_lower)
                if filter_match:
                    col_name = self._find_column(filter_match.group(1), df)
                    value = filter_match.group(2).strip()
                    if col_name:
                        count = len(df[df[col_name].astype(str).str.lower() == value.lower()])
                        return {
                            "success": True,
                            "answer": f"There are {count} rows where {col_name} = '{value}'",
                            "confidence": ConfidenceLevel.HIGH.value,
                            "columns_used": [col_name],
                            "reasoning_steps": [
                                f"Applied filter: {col_name} = '{value}'",
                                f"Counted rows: {count}"
                            ]
                        }
                else:
                    return {
                        "success": True,
                        "answer": f"The dataset contains {len(df)} rows",
                        "confidence": ConfidenceLevel.HIGH.value,
                        "reasoning_steps": [f"Total row count: {len(df)}"]
                    }
            
            minmax_match = re.search(r'(?:max(?:imum)?|min(?:imum)?)\s+(?:of\s+)?["\']?(\w+)["\']?', query_lower)
            if minmax_match:
                col_name = self._find_column(minmax_match.group(1), df)
                is_max = 'max' in query_lower
                if col_name and df[col_name].dtype in [np.int64, np.float64, 'int64', 'float64']:
                    result = df[col_name].max() if is_max else df[col_name].min()
                    op_name = "maximum" if is_max else "minimum"
                    return {
                        "success": True,
                        "answer": f"The {op_name} value of {col_name} is {result:,.2f}",
                        "confidence": ConfidenceLevel.HIGH.value,
                        "columns_used": [col_name],
                        "reasoning_steps": [
                            f"Identified column: {col_name}",
                            f"Applied {'max()' if is_max else 'min()'} operation",
                            f"Result: {result:,.2f}"
                        ]
                    }
            
        except Exception as e:
            logger.debug(f"Direct execution failed: {str(e)}")
        
        return {"success": False}
    
    def _find_column(self, search_term: str, df: pd.DataFrame) -> Optional[str]:
        search_lower = search_term.lower()
        
        for col in df.columns:
            if col.lower() == search_lower:
                return col
        
        for col in df.columns:
            if search_lower in col.lower() or col.lower() in search_lower:
                return col
        
        cleaned_search = re.sub(r'(s|es|_col|_column|col_)$', '', search_lower)
        for col in df.columns:
            cleaned_col = re.sub(r'(s|es|_col|_column|col_)$', '', col.lower())
            if cleaned_search == cleaned_col:
                return col
        
        return None
    
    async def _llm_guided_execution(
        self,
        query: str,
        df: pd.DataFrame,
        df_info: Dict[str, Any],
        include_reasoning: bool
    ) -> Dict[str, Any]:
        
        prompt = EXCEL_AGENT_PROMPT.format(
            columns=df_info["columns"],
            row_count=df_info["row_count"],
            dtypes=df_info["dtypes"],
            sample_data=df_info["sample_data"],
            query=query
        )
        
        prompt += "\n\n" + EXCEL_STRICT_RULES
        
        prompt += """

Generate Python pandas code to answer this query. Format your response as:
REASONING:
[Your step-by-step reasoning]

CODE:
```python
# Your pandas code here
result = ...
```

ANSWER:
[The final answer based on the code execution]
"""
        
        try:
            response = await groq_client.generate(
                prompt=prompt,
                system_prompt=EXCEL_QUERY_SYSTEM_PROMPT,
                temperature=0.1
            )
            
            execution_result = await self._parse_and_execute(response, df)
            
            if execution_result["success"]:
                return execution_result
            
            answer = self._extract_answer(response)
            return {
                "success": True,
                "answer": answer,
                "confidence": ConfidenceLevel.MEDIUM.value,
                "reasoning_steps": self._extract_reasoning_steps(response) if include_reasoning else None,
                "columns_used": self._extract_columns_used(response, df_info["columns"])
            }
            
        except Exception as e:
            logger.error(f"LLM-guided execution failed: {str(e)}")
            return {
                "success": True,
                "answer": ERROR_MESSAGES["no_data_found"],
                "confidence": ConfidenceLevel.LOW.value
            }
    
    async def _parse_and_execute(self, response: str, df: pd.DataFrame) -> Dict[str, Any]:
        try:
            code_match = re.search(r'```python\s*(.*?)\s*```', response, re.DOTALL)
            if not code_match:
                return {"success": False}
            
            code = code_match.group(1)
            
            forbidden_patterns = [
                r'exec\s*\(', r'eval\s*\(', r'import\s+os', r'import\s+sys',
                r'open\s*\(', r'__', r'subprocess', r'system\s*\('
            ]
            
            for pattern in forbidden_patterns:
                if re.search(pattern, code, re.IGNORECASE):
                    logger.warning(f"Blocked potentially dangerous code: {pattern}")
                    return {"success": False}
            
            safe_globals = {
                "df": df.copy(),
                "pd": pd,
                "np": np,
            }
            safe_locals = {}
            
            exec(code, safe_globals, safe_locals)
            
            result = safe_locals.get("result")
            
            if result is not None:
                if isinstance(result, (pd.DataFrame, pd.Series)):
                    answer = result.to_string()
                    if len(answer) > 1000:
                        answer = answer[:1000] + "..."
                elif isinstance(result, (int, float, np.number)):
                    answer = f"{result:,.2f}" if isinstance(result, float) else str(result)
                else:
                    answer = str(result)
                
                return {
                    "success": True,
                    "answer": answer,
                    "confidence": ConfidenceLevel.HIGH.value,
                    "reasoning_steps": [
                        "Executed pandas operation",
                        f"Result computed successfully"
                    ]
                }
            
            return {"success": False}
            
        except Exception as e:
            logger.warning(f"Code execution failed: {str(e)}")
            return {"success": False}
    
    def _extract_answer(self, response: str) -> str:
        answer_match = re.search(r'ANSWER:\s*(.*?)(?=$|\n\n)', response, re.DOTALL | re.IGNORECASE)
        if answer_match:
            return answer_match.group(1).strip()
        
        paragraphs = response.strip().split('\n\n')
        return paragraphs[-1] if paragraphs else ERROR_MESSAGES["no_data_found"]
    
    def _extract_reasoning_steps(self, response: str) -> List[str]:
        reasoning_match = re.search(r'REASONING:\s*(.*?)(?=CODE:|ANSWER:|$)', response, re.DOTALL | re.IGNORECASE)
        if reasoning_match:
            text = reasoning_match.group(1).strip()
            steps = [s.strip() for s in text.split('\n') if s.strip()]
            return steps[:10]  # Limit to 10 steps
        return []
    
    def _extract_columns_used(self, response: str, available_columns: List[str]) -> List[str]:
        used = []
        response_lower = response.lower()
        
        for col in available_columns:
            if col.lower() in response_lower:
                used.append(col)
        
        return used
    
    async def _build_sources(
        self,
        document_ids: List[str],
        result: Dict[str, Any]
    ) -> List[SourceReference]:
        sources = []
        
        for doc_id in document_ids:
            doc = await mongodb_service.get_document(doc_id)
            if doc:
                sources.append(SourceReference(
                    document_id=doc_id,
                    document_name=doc.filename,
                    source_type=doc.file_type.value,
                    rows_used=result.get("rows_used"),
                    columns_used=result.get("columns_used")
                ))
        
        return sources
    
    def _create_no_data_response(
        self,
        document_ids: List[str],
        start_time: datetime,
        reason: str
    ) -> QueryResponse:
        processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return QueryResponse(
            success=True,
            answer=f"{ERROR_MESSAGES['no_data_found']} Reason: {reason}",
            confidence=ConfidenceLevel.LOW.value,
            source="none",
            sources=[],
            metadata=QueryMetadata(
                intent="excel_query",
                documents_searched=document_ids,
                processing_time_ms=processing_time,
                model_used="pandas"
            )
        )
    
    def clear_cache(self, document_id: Optional[str] = None) -> None:
        if document_id:
            self._df_cache.pop(document_id, None)
        else:
            self._df_cache.clear()


excel_query_service = ExcelQueryService()


async def get_excel_query_service() -> ExcelQueryService:
    return excel_query_service
