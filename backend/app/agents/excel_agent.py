from typing import Optional, List, Dict, Any
import pandas as pd
import numpy as np

from langchain_experimental.agents.agent_toolkits import create_pandas_dataframe_agent
from langchain.agents.agent_types import AgentType

from app.core.constants import ConfidenceLevel
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client
from app.services.llm.prompts import EXCEL_QUERY_SYSTEM_PROMPT

logger = get_logger(__name__)


class ExcelAgent:
    
    def __init__(self):
        self._agent = None
    
    async def create_agent_for_dataframe(self, df: pd.DataFrame):
        if not groq_client._initialized:
            await groq_client.initialize()
        
        self._agent = create_pandas_dataframe_agent(
            llm=groq_client.llm,
            df=df,
            verbose=True,
            agent_type=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
            allow_dangerous_code=True,
            prefix=EXCEL_QUERY_SYSTEM_PROMPT,
            max_iterations=5,
            early_stopping_method="generate"
        )
        
        return self._agent
    
    async def execute_query(
        self,
        query: str,
        df: pd.DataFrame,
        show_reasoning: bool = False
    ) -> Dict[str, Any]:
        try:
            agent = await self.create_agent_for_dataframe(df)
            
            enhanced_query = f"""
{query}

IMPORTANT INSTRUCTIONS:
1. Only use data that exists in the DataFrame
2. Show your calculation steps
3. If the data doesn't contain the requested information, say so clearly
4. Provide exact numerical results - no approximations
5. List which columns and rows you used
"""
            
            result = agent.invoke({"input": enhanced_query})
            
            output = result.get("output", "")
            
            validation = self._validate_result(output, df)
            
            return {
                "success": True,
                "answer": output,
                "confidence": validation["confidence"],
                "reasoning_steps": self._extract_steps(result) if show_reasoning else None,
                "validation": validation
            }
            
        except Exception as e:
            logger.error(f"Excel agent execution failed: {str(e)}")
            return {
                "success": False,
                "answer": f"Failed to execute query: {str(e)}",
                "confidence": ConfidenceLevel.LOW.value
            }
    
    def _validate_result(self, output: str, df: pd.DataFrame) -> Dict[str, Any]:
        validation = {
            "confidence": ConfidenceLevel.HIGH.value,
            "warnings": []
        }
        
        output_lower = output.lower()
        
        uncertainty_phrases = [
            "i think", "probably", "might be", "approximately",
            "around", "roughly", "estimate", "assume"
        ]
        
        for phrase in uncertainty_phrases:
            if phrase in output_lower:
                validation["confidence"] = ConfidenceLevel.MEDIUM.value
                validation["warnings"].append(f"Response contains uncertainty indicator: '{phrase}'")
        
        not_found_phrases = [
            "not found", "not available", "doesn't exist",
            "cannot find", "no data", "missing"
        ]
        
        for phrase in not_found_phrases:
            if phrase in output_lower:
                validation["confidence"] = ConfidenceLevel.LOW.value
                validation["warnings"].append("Response indicates missing data")
                break
        
        for col in df.columns:
            if col.lower() not in output_lower:
                continue
        
        return validation
    
    def _extract_steps(self, result: Dict) -> List[str]:
        steps = []
        
        if "intermediate_steps" in result:
            for step in result["intermediate_steps"]:
                if isinstance(step, tuple) and len(step) >= 2:
                    action = step[0]
                    observation = step[1]
                    
                    if hasattr(action, "log"):
                        steps.append(f"Thought: {action.log}")
                    if observation:
                        steps.append(f"Result: {str(observation)[:200]}")
        
        return steps[:10]


class SafeDataFrameExecutor:
    
    ALLOWED_OPERATIONS = {
        'sum', 'mean', 'median', 'min', 'max', 'count', 'std', 'var',
        'head', 'tail', 'sample', 'iloc', 'loc', 'at', 'iat',
        'query', 'filter', 'where', 'mask',
        'sort_values', 'sort_index', 'groupby', 'pivot_table',
        'describe', 'info', 'shape', 'columns', 'dtypes', 'index'
    }
    
    FORBIDDEN_OPERATIONS = {
        'eval', 'exec', 'compile', '__import__', 'open', 'input',
        'os', 'sys', 'subprocess', 'pickle', 'marshal'
    }
    
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()
    
    def execute(self, operation: str) -> Any:
        operation_lower = operation.lower()
        for forbidden in self.FORBIDDEN_OPERATIONS:
            if forbidden in operation_lower:
                raise SecurityError(f"Operation '{forbidden}' is not allowed")
        
        safe_env = {
            'df': self.df,
            'pd': pd,
            'np': np,
        }
        
        try:
            result = eval(f"df.{operation}", {"__builtins__": {}}, safe_env)
            return result
        except Exception as e:
            raise ExecutionError(f"Failed to execute operation: {str(e)}")
    
    def aggregate(self, column: str, operation: str) -> Any:
        if operation not in ['sum', 'mean', 'median', 'min', 'max', 'count', 'std']:
            raise ValueError(f"Unknown aggregation: {operation}")
        
        if column not in self.df.columns:
            raise ValueError(f"Column '{column}' not found")
        
        return getattr(self.df[column], operation)()
    
    def filter_rows(self, condition: str) -> pd.DataFrame:
        try:
            return self.df.query(condition)
        except Exception as e:
            raise ExecutionError(f"Invalid filter condition: {str(e)}")
    
    def group_aggregate(
        self,
        group_by: List[str],
        agg_column: str,
        agg_func: str
    ) -> pd.DataFrame:
        if not all(col in self.df.columns for col in group_by):
            raise ValueError("Invalid group by columns")
        
        if agg_column not in self.df.columns:
            raise ValueError(f"Aggregation column '{agg_column}' not found")
        
        return self.df.groupby(group_by)[agg_column].agg(agg_func).reset_index()


class SecurityError(Exception):
    pass


class ExecutionError(Exception):
    pass


excel_agent = ExcelAgent()


async def get_excel_agent() -> ExcelAgent:
    return excel_agent
