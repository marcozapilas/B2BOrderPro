"""
BREVO Email notification service for Homend B2B Platform
Handles proforma notifications and other customer communications using BREVO API
"""
import os
import logging
from flask import current_app, request
import sib_api_v3_sdk
from sib_api_v3_sdk.rest import ApiException

# Configure logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

def get_base_url():
    """Get the base URL for the application"""
    try:
        # Get the current request URL root if available
        if request:
            return request.url_root.rstrip('/')
    except:
        pass
    
    # Use the actual Replit domain
    repl_slug = os.environ.get('REPL_SLUG', 'workspace')
    repl_owner = os.environ.get('REPL_OWNER', 'mehmetfatihkil1')
    
    # Build Replit URL
    return f'https://{repl_slug}.{repl_owner}.replit.app'

def send_proforma_notification(order, customer_notes=""):
    """
    Send proforma notification email to customer using BREVO
    
    Args:
        order: Order object with customer and order details
        customer_notes: Optional notes from admin to customer
    """
    try:
        brevo_api_key = os.environ.get('BREVO_API_KEY')
        if not brevo_api_key:
            logger.warning("BREVO_API_KEY not found. Email notification skipped.")
            return False
        
        # Configure BREVO API
        configuration = sib_api_v3_sdk.Configuration()
        configuration.api_key['api-key'] = brevo_api_key
        api_instance = sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))
        
        # Email configuration
        from_email = "admin@homend.uk"
        to_email = order.customer.email
        subject = f"Proforma Invoice Ready - Order {order.order_id}"
        
        # Create HTML email content
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .header {{ background-color: #0d6efd; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .order-details {{ background-color: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; }}
                .footer {{ background-color: #f8f9fa; padding: 15px; text-align: center; color: #666; }}
                .btn {{ background-color: #0d6efd; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block; margin: 10px 0; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Homend B2B</h1>
                <h2>Proforma Invoice Ready</h2>
            </div>
            
            <div class="content">
                <p>Dear {order.customer.contact_person},</p>
                
                <p>Great news! Your proforma invoice is ready for order <strong>{order.order_id}</strong>.</p>
                
                <div class="order-details">
                    <h3>Order Details:</h3>
                    <p><strong>Order ID:</strong> {order.order_id}</p>
                    <p><strong>Company:</strong> {order.customer.company_name}</p>
                    <p><strong>Total Value:</strong> £{order.total_value:.2f}</p>
                    <p><strong>Items:</strong> {len(order.order_items)} products</p>
                    <p><strong>Order Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                </div>
                
                {f'<div style="background-color: #e7f3ff; padding: 15px; border-radius: 8px; margin: 20px 0;"><h4>Message from Admin:</h4><p>{customer_notes}</p></div>' if customer_notes else ''}
                
                <p>To view your proforma invoice and make payment:</p>
                
                <p style="text-align: center;">
                    <a href="{get_base_url()}/customer/order/{order.order_id}" class="btn">
                        View Order & Proforma
                    </a>
                </p>
                
                <h3>Next Steps:</h3>
                <ol>
                    <li>Review the proforma invoice details</li>
                    <li>Make payment according to the payment terms</li>
                    <li>Upload payment confirmation through your order page</li>
                    <li>We'll process your order for dispatch once payment is confirmed</li>
                </ol>
                
                <p>If you have any questions about your order or payment, please don't hesitate to contact us.</p>
                
                <p>Best regards,<br>
                <strong>Homend B2B Team</strong><br>
                Email: admin@homend.uk</p>
            </div>
            
            <div class="footer">
                <p>This is an automated notification from Homend B2B Platform.<br>
                Please do not reply to this email.</p>
            </div>
        </body>
        </html>
        """
        
        # Create BREVO email object
        send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
            to=[{"email": to_email, "name": order.customer.contact_person}],
            bcc=[{"email": "fatih.kilickiran@homend.uk", "name": "Fatih Kilickiran"}],
            sender={"email": from_email, "name": "Homend B2B"},
            subject=subject,
            html_content=html_content
        )
        
        # Send email
        response = api_instance.send_transac_email(send_smtp_email)
        
        logger.info(f"Proforma notification sent to {to_email} for order {order.order_id}")
        logger.info(f"BREVO response: {response}")
        
        return True
        
    except ApiException as e:
        logger.error(f"BREVO API exception when sending proforma notification: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to send proforma notification: {str(e)}")
        return False


def send_dispatch_notification(order, tracking_id, dispatch_notes=""):
    """
    Send dispatch notification email to customer with tracking information using BREVO
    
    Args:
        order: Order object with customer and order details
        tracking_id: Tracking/shipment ID
        dispatch_notes: Optional dispatch notes from admin
    """
    try:
        brevo_api_key = os.environ.get('BREVO_API_KEY')
        if not brevo_api_key:
            logger.warning("BREVO_API_KEY not found. Email notification skipped.")
            return False
        
        # Configure BREVO API
        configuration = sib_api_v3_sdk.Configuration()
        configuration.api_key['api-key'] = brevo_api_key
        api_instance = sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))
        
        # Email configuration
        from_email = "admin@homend.uk"
        to_email = order.customer.email
        subject = f"Order Dispatched - Tracking ID: {tracking_id} - Order {order.order_id}"
        
        # Create HTML email content
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .header {{ background-color: #28a745; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .tracking-info {{ background-color: #d4edda; padding: 15px; border-radius: 8px; margin: 20px 0; border-left: 4px solid #28a745; }}
                .order-details {{ background-color: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; }}
                .footer {{ background-color: #f8f9fa; padding: 15px; text-align: center; color: #666; }}
                .btn {{ background-color: #28a745; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block; margin: 10px 0; }}
                .tracking-number {{ font-size: 18px; font-weight: bold; color: #28a745; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Homend B2B</h1>
                <h2>🚚 Order Dispatched</h2>
            </div>
            
            <div class="content">
                <p>Dear {order.customer.contact_person},</p>
                
                <p>Great news! Your order <strong>{order.order_id}</strong> has been dispatched and is on its way to you.</p>
                
                <div class="tracking-info">
                    <h3>📦 Tracking Information</h3>
                    <p><strong>Tracking ID:</strong> <span class="tracking-number">{tracking_id}</span></p>
                    {f'<p><strong>Dispatch Notes:</strong> {dispatch_notes}</p>' if dispatch_notes else ''}
                    <p><strong>Dispatch Date:</strong> {order.updated_at.strftime('%Y-%m-%d %H:%M')}</p>
                </div>
                
                <div class="order-details">
                    <h3>Order Summary:</h3>
                    <p><strong>Order ID:</strong> {order.order_id}</p>
                    <p><strong>Company:</strong> {order.customer.company_name}</p>
                    <p><strong>Total Value:</strong> £{order.total_value:.2f}</p>
                    <p><strong>Items:</strong> {len(order.order_items)} products</p>
                </div>
                
                <p style="text-align: center;">
                    <a href="{get_base_url()}/customer/order/{order.order_id}" class="btn">
                        View Order Details
                    </a>
                </p>
                
                <h3>What's Next?</h3>
                <ul>
                    <li>You can track your shipment using the tracking ID above</li>
                    <li>Estimated delivery will depend on your location and courier service</li>
                    <li>You will receive updates as your package moves through the delivery network</li>
                    <li>Contact us if you have any questions about your shipment</li>
                </ul>
                
                <p>Thank you for choosing Homend B2B. We hope you enjoy your products!</p>
                
                <p>Best regards,<br>
                <strong>Homend B2B Team</strong><br>
                Email: admin@homend.uk</p>
            </div>
            
            <div class="footer">
                <p>This is an automated notification from Homend B2B Platform.<br>
                Keep this email for your records and tracking reference.</p>
            </div>
        </body>
        </html>
        """
        
        # Create BREVO email object
        send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
            to=[{"email": to_email, "name": order.customer.contact_person}],
            bcc=[{"email": "fatih.kilickiran@homend.uk", "name": "Fatih Kilickiran"}],
            sender={"email": from_email, "name": "Homend B2B"},
            subject=subject,
            html_content=html_content
        )
        
        # Send email
        response = api_instance.send_transac_email(send_smtp_email)
        
        logger.info(f"Dispatch notification sent to {to_email} for order {order.order_id} with tracking {tracking_id}")
        logger.info(f"BREVO response: {response}")
        
        return True
        
    except ApiException as e:
        logger.error(f"BREVO API exception when sending dispatch notification: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to send dispatch notification: {str(e)}")
        return False


def send_order_status_notification(order, status_change_reason=""):
    """
    Send order status change notification to customer using BREVO
    
    Args:
        order: Order object
        status_change_reason: Reason for status change
    """
    try:
        brevo_api_key = os.environ.get('BREVO_API_KEY')
        if not brevo_api_key:
            logger.warning("BREVO_API_KEY not found. Email notification skipped.")
            return False
        
        # Configure BREVO API
        configuration = sib_api_v3_sdk.Configuration()
        configuration.api_key['api-key'] = brevo_api_key
        api_instance = sib_api_v3_sdk.TransactionalEmailsApi(sib_api_v3_sdk.ApiClient(configuration))
        
        # Email configuration
        from_email = "admin@homend.uk"
        to_email = order.customer.email
        subject = f"Order Status Update - Order {order.order_id}"
        
        # Status descriptions
        status_descriptions = {
            'pending': 'Your order is waiting for admin review',
            'admin_reviewing': 'Your order is currently under review by our team',
            'customer_approval': 'Your order requires your approval - please review the changes',
            'admin_approved': 'Your order has been approved and proforma is being prepared',
            'proforma_uploaded': 'Proforma invoice is ready - payment required',
            'payment_received': 'Payment confirmed - preparing for dispatch',
            'dispatched': 'Your order has been dispatched'
        }
        
        status_description = status_descriptions.get(order.status, f'Status: {order.status}')
        
        # Create email content
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .header {{ background-color: #0d6efd; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; }}
                .status-update {{ background-color: #f8f9fa; padding: 15px; border-radius: 8px; margin: 20px 0; }}
                .footer {{ background-color: #f8f9fa; padding: 15px; text-align: center; color: #666; }}
                .btn {{ background-color: #0d6efd; color: white; padding: 12px 24px; text-decoration: none; border-radius: 5px; display: inline-block; margin: 10px 0; }}
            </style>
        </head>
        <body>
            <div class="header">
                <h1>Homend B2B</h1>
                <h2>Order Status Update</h2>
            </div>
            
            <div class="content">
                <p>Dear {order.customer.contact_person},</p>
                
                <p>There's an update on your order <strong>{order.order_id}</strong>.</p>
                
                <div class="status-update">
                    <h3>New Status: {order.status.replace('_', ' ').title()}</h3>
                    <p>{status_description}</p>
                    {f'<p><strong>Reason:</strong> {status_change_reason}</p>' if status_change_reason else ''}
                </div>
                
                <p style="text-align: center;">
                    <a href="{get_base_url()}/customer/order/{order.order_id}" class="btn">
                        View Order Details
                    </a>
                </p>
                
                <p>Best regards,<br>
                <strong>Homend B2B Team</strong></p>
            </div>
            
            <div class="footer">
                <p>This is an automated notification from Homend B2B Platform.</p>
            </div>
        </body>
        </html>
        """
        
        # Create BREVO email object
        send_smtp_email = sib_api_v3_sdk.SendSmtpEmail(
            to=[{"email": to_email, "name": order.customer.contact_person}],
            bcc=[{"email": "fatih.kilickiran@homend.uk", "name": "Fatih Kilickiran"}],
            sender={"email": from_email, "name": "Homend B2B"},
            subject=subject,
            html_content=html_content
        )
        
        # Send email
        response = api_instance.send_transac_email(send_smtp_email)
        
        logger.info(f"Status notification sent to {to_email} for order {order.order_id}")
        return True
        
    except ApiException as e:
        logger.error(f"BREVO API exception when sending status notification: {e}")
        return False
    except Exception as e:
        logger.error(f"Failed to send status notification: {str(e)}")
        return False