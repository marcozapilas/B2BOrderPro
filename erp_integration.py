#!/usr/bin/env python3
"""ERP Integration Services"""

import requests
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
import logging

class ERPIntegrationService:
    """Base class for ERP integrations"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.api_endpoint = config.get('api_endpoint')
        self.api_key = os.environ.get(config.get('api_key_name', ''))
        
    def authenticate(self) -> bool:
        """Test API connection"""
        try:
            headers = self._get_headers()
            response = requests.get(f"{self.api_endpoint}/test", headers=headers, timeout=10)
            return response.status_code == 200
        except Exception as e:
            logging.error(f"ERP authentication failed: {e}")
            return False
    
    def _get_headers(self) -> Dict[str, str]:
        """Get API headers"""
        return {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
    
    def sync_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Sync order to ERP system"""
        raise NotImplementedError
    
    def sync_customer(self, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Sync customer to ERP system"""
        raise NotImplementedError
    
    def get_inventory(self, product_sku: str) -> Optional[int]:
        """Get inventory level from ERP"""
        raise NotImplementedError

class QuickBooksIntegration(ERPIntegrationService):
    """QuickBooks Online integration"""
    
    def sync_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create invoice in QuickBooks"""
        try:
            # Transform order data to QuickBooks format
            qb_invoice = {
                "Line": [],
                "CustomerRef": {
                    "value": order_data.get('customer_id', '1')
                },
                "TxnDate": datetime.now().strftime('%Y-%m-%d'),
                "DueDate": (datetime.now().replace(day=28) if datetime.now().day > 28 
                           else datetime.now().replace(day=datetime.now().day + 30)).strftime('%Y-%m-%d')
            }
            
            # Add line items
            for item in order_data.get('items', []):
                qb_invoice["Line"].append({
                    "Amount": float(item['subtotal']),
                    "DetailType": "SalesItemLineDetail",
                    "SalesItemLineDetail": {
                        "ItemRef": {"value": item['product_id']},
                        "Qty": item['quantity'],
                        "UnitPrice": float(item['unit_price'])
                    }
                })
            
            headers = self._get_headers()
            response = requests.post(
                f"{self.api_endpoint}/invoice",
                headers=headers,
                json=qb_invoice,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    'success': True,
                    'external_id': result.get('Id'),
                    'invoice_number': result.get('DocNumber'),
                    'data': result
                }
            else:
                return {
                    'success': False,
                    'error': f"QuickBooks API error: {response.status_code}",
                    'message': response.text
                }
                
        except Exception as e:
            logging.error(f"QuickBooks sync error: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def sync_customer(self, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create customer in QuickBooks"""
        try:
            qb_customer = {
                "Name": customer_data.get('company_name'),
                "CompanyName": customer_data.get('company_name'),
                "PrimaryEmailAddr": {
                    "Address": customer_data.get('email')
                },
                "PrimaryPhone": {
                    "FreeFormNumber": customer_data.get('phone', '')
                }
            }
            
            headers = self._get_headers()
            response = requests.post(
                f"{self.api_endpoint}/customer",
                headers=headers,
                json=qb_customer,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    'success': True,
                    'external_id': result.get('Id'),
                    'data': result
                }
            else:
                return {
                    'success': False,
                    'error': f"QuickBooks customer sync error: {response.status_code}"
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

class XeroIntegration(ERPIntegrationService):
    """Xero accounting integration"""
    
    def sync_order(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create invoice in Xero"""
        try:
            xero_invoice = {
                "Type": "ACCREC",
                "Contact": {
                    "ContactID": order_data.get('customer_id')
                },
                "Date": datetime.now().strftime('%Y-%m-%d'),
                "DueDate": (datetime.now().replace(day=28) if datetime.now().day > 28 
                           else datetime.now().replace(day=datetime.now().day + 30)).strftime('%Y-%m-%d'),
                "LineItems": []
            }
            
            # Add line items
            for item in order_data.get('items', []):
                xero_invoice["LineItems"].append({
                    "Description": item.get('product_name', ''),
                    "Quantity": item['quantity'],
                    "UnitAmount": float(item['unit_price']),
                    "LineAmount": float(item['subtotal'])
                })
            
            headers = self._get_headers()
            response = requests.post(
                f"{self.api_endpoint}/Invoices",
                headers=headers,
                json={"Invoices": [xero_invoice]},
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                invoice = result.get('Invoices', [{}])[0]
                return {
                    'success': True,
                    'external_id': invoice.get('InvoiceID'),
                    'invoice_number': invoice.get('InvoiceNumber'),
                    'data': invoice
                }
            else:
                return {
                    'success': False,
                    'error': f"Xero API error: {response.status_code}"
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': str(e)
            }

def get_erp_integration(system_name: str, config: Dict[str, Any]) -> Optional[ERPIntegrationService]:
    """Factory function to get ERP integration instance"""
    
    integrations = {
        'quickbooks': QuickBooksIntegration,
        'xero': XeroIntegration,
    }
    
    integration_class = integrations.get(system_name.lower())
    if integration_class:
        return integration_class(config)
    
    return None